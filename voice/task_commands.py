"""Spoken task commands. Python only, no model call, and the same safe Tasks.md writes as the Tasks screen (services/tasks.py).
  add     "add task buy milk", "remind me to call the bank", "put milk on my list"
  edit    "change task 2 to buy milk"
  delete  "delete task 2"
  undo    "undo that" (after a spoken delete)
  ask     "can you add a task" / "can you change a task" / "can you delete a task": the assistant says yes and asks what it needs
          ("What is the task?", "Which task, and to what?", "Which one?"), and the next message is the answer.
"never mind" drops a question the assistant asked. So does a new task command, its activation phrase, or two answers it cannot use.

Like voice/commands.py, a command may start with the assistant's name, and the patterns are built when first needed: the name is
only known after settings.load(), and they are built again if it changes."""

import asyncio
import re
import time
from types import SimpleNamespace

import appstate
import settings
from settings import HIDE_TASKS
from services.tasks import (
    CALENDAR_PREFIX,
    add_task_sync,
    clean_task_text,
    delete_task_sync,
    edit_task_sync,
    refresh_tasks,
    restore_task_sync,
)
from voice.activation import is_activation
from voice.commands import COMMAND_TAIL, address_pattern, command_lead, plain_words

_NUMBERS = {w: i for i, w in enumerate("zero one two three four five six seven eight nine ten".split())}
_NUMBERS.update({w: i for i, w in enumerate("first second third fourth fifth sixth seventh eighth ninth tenth".split(), 1)})
_REF = r"(?:the\s+)?task\s+"
_ABLE = r"(?:(?:are\s+you\s+able\s+to|is\s+it\s+possible\s+to|do\s+you\s+know\s+how\s+to)\s+)?"
_A = r"(?:(?:a|an|another|one|new|my|the)\s+)*"
_A_NEW = r"(?:(?:a|an|another|one|new)\s+)*"
_ADD_VERB = r"(?:add\s+" + _A + r"|(?:create|make|start)\s+" + _A_NEW + r")"  # make, create and start never take "the" or "my"
_NOT_A_LIST = r"(?!\s+(?:list|lists|manager|screen|page|card|panel|view|bar|app)\b)"  # "start the task list" is not a new task
_TASKS = r"tasks?\b" + _NOT_A_LIST
_TASK = r"task\b" + _NOT_A_LIST
_EDIT = r"(?:change|edit|rename|update|modify)"
_DELETE = r"(?:delete|remove|erase|get\s+rid\s+of)"
_LEADING_TASK = re.compile(r"^(?:(?:a|an|new|my|the)\s+)*task\b[\s:,\-]*(?:(?:called|named|saying|that\s+says|to)\s+)?", re.I)
CANCEL = re.compile(
    r"^\s*(?:(?:oh|okay|ok|no|nope)[,\s]+)?(?:never\s*mind|cancel(?:\s+that|\s+it)?|forget\s+(?:it|that)|leave\s+it|skip\s+it"
    r"|no(?:pe)?(?:\s+thanks?)?|nothing|stop)\s*[.!?]*\s*$",
    re.I,
)


def _compile(address):
    """Every task pattern, each of which may start with the address (see voice.commands.command_lead)."""
    lead = command_lead(address)
    ns = SimpleNamespace(
        delete=re.compile(lead + _DELETE + r"\s+" + _REF + r"(.+?)" + COMMAND_TAIL, re.I),
        edit=re.compile(lead + r"(?:change|edit|rename|update)\s+" + _REF + r"(.+?)\s+to\s+(.+?)" + COMMAND_TAIL, re.I),
        undo=re.compile(
            lead + r"(?:undo(?:\s+(?:that|the\s+(?:last\s+)?(?:task\s+)?(?:delete|deletion|removal)|delete))?"
            r"|(?:put|bring)\s+(?:that|the\s+task)\s+back|restore\s+(?:that|the\s+(?:last\s+)?task))" + COMMAND_TAIL,
            re.I,
        ),
        # "can you add a task": no text yet, so the assistant asks for it
        add_ask=re.compile(lead + _ABLE + _ADD_VERB + _TASKS + COMMAND_TAIL, re.I),
        add_ask2=re.compile(
            lead + _ABLE + r"(?:add|put)\s+(?:something|an?\s+item|one)\s+(?:on|to|onto)\s+(?:my|the)\s+(?:task\s+)?(?:list|tasks)" + COMMAND_TAIL,
            re.I,
        ),
        edit_ask=re.compile(lead + _ABLE + _EDIT + r"\s+" + _A + _TASKS + COMMAND_TAIL, re.I),
        delete_ask=re.compile(lead + _ABLE + _DELETE + r"\s+" + _A + _TASKS + COMMAND_TAIL, re.I),
        # the text is in the sentence
        add_list=re.compile(
            lead + _ABLE + r"(?:add|put)\s+(.+?)\s+(?:on|to|onto|in|into)\s+(?:my|the)\s+(?:task\s+list|tasks|to-?do\s+list|list)" + COMMAND_TAIL,
            re.I,
        ),
        remind=re.compile(lead + r"remind\s+me\s+to\s+(.+?)" + COMMAND_TAIL, re.I),
        add=re.compile(
            lead + _ABLE + _ADD_VERB + _TASK + r"[\s:,\-]*(?:(?:called|named|saying|that\s+says|to)\s+)?(.+?)" + COMMAND_TAIL, re.I
        ),
    )
    ns.all = (ns.add_ask, ns.add_ask2, ns.edit_ask, ns.delete_ask, ns.add_list, ns.remind, ns.add, ns.edit, ns.delete, ns.undo)
    return ns


_compiled = {"address": None, "patterns": None}


def _patterns():
    address = address_pattern()
    if _compiled["address"] != address:
        _compiled["address"], _compiled["patterns"] = address, _compile(address)
    return _compiled["patterns"]


PENDING_SECONDS = 120  # a question the assistant asked is forgotten after this long
_pending = {}  # session id -> {"kind": add | edit | edit_to | delete, "task": text, "at": time, "tries": n}
UNDO_SECONDS = 600  # "undo that" only brings back a task deleted this recently
_last_deleted = None  # (text, line number, copies of that text left, time) of the task deleted by voice, for "undo that"


def _open_tasks():
    """The open tasks as the page numbers them: Tasks.md rows first, calendar rows (not changeable) after."""
    return [t for t in appstate.TASKS_INFO if not t.startswith(CALENDAR_PREFIX)]


def _pick(tasks, said):
    """(task text, None) for the one task named, else (None, the line to say), or (None, None) when no task is named. A number,
    "second" or "the last one" counts from 1 as on screen."""
    tail = settings.address_tail()
    raw = plain_words(re.sub(r"^(?:number|no)\s+", "", said.strip(), flags=re.I))
    if not raw:
        return None, f"Which task{tail}?"
    word = re.sub(r"\s+(?:one|task)$", "", re.sub(r"^(?:(?:the|task)\s+)+", "", raw))
    num = len(tasks) if word == "last" and tasks else (int(word) if word.isascii() and word.isdigit() else _NUMBERS.get(word))
    if num is not None:
        if 1 <= num <= len(tasks):
            return tasks[num - 1], None
        return None, f"I only see {len(tasks)} open tasks{tail}."
    for key in dict.fromkeys((raw, word)):  # as said, then without "the ... one"
        exact = [t for t in tasks if plain_words(t) == key]
        hits = exact or ([t for t in tasks if key in plain_words(t)] if len(key) >= 4 else [])
        if len(hits) == 1:
            return hits[0], None
        if len(hits) > 1:
            return None, f"{len(hits)} tasks match {key}{tail}. Say the number instead."
    return None, None  # names no task: ordinary talk ("remove task list from the screen") goes on to the model


async def _add(text):
    """Writes one new task and says so. None when nothing is left of `text` after cleaning."""
    text = clean_task_text(text.strip(" \t.,;:!?-"))
    if not text:
        return None
    await asyncio.to_thread(add_task_sync, text)
    await asyncio.to_thread(refresh_tasks)
    print(f"  Task added by voice: {text[:60]}", flush=True)
    return f"Added: {text}."


async def _edit(task, new):
    tail = settings.address_tail()
    new = clean_task_text(new.strip(" \t,;:!?-"))
    if not new:
        return f"Change it to what{tail}?"
    ok = await asyncio.to_thread(edit_task_sync, task, new)
    await asyncio.to_thread(refresh_tasks)
    return f"Changed it to: {new}." if ok else f"That task is no longer in the list{tail}."


async def _delete(task):
    global _last_deleted
    index = await asyncio.to_thread(delete_task_sync, task)
    after = await asyncio.to_thread(refresh_tasks)
    if index is None:
        return f"That task is no longer in the list{settings.address_tail()}."
    _last_deleted = (task, index, after.count(task), time.time())
    return f"Deleted: {task}. Say undo that to bring it back."


def _split_edit_answer(tasks, said):
    """"task 2 to buy milk" -> (task, new text). A "to" inside the task's own words is tried too. (task, None) when only a task
    is named; (None, line) when it cannot be used; (None, None) when it names no task."""
    body = re.sub(r"^\s*(?:the\s+)?(?:task\s+)?", "", said.strip(), flags=re.I)
    for m in re.finditer(r"\s+to\s+", body, re.I):
        task, _ = _pick(tasks, body[: m.start()])
        if task:
            return task, body[m.end():]
    task, problem = _pick(tasks, body)
    return (task, None) if task else (None, problem)


async def _answer(session_id, pend, text, tasks_off):
    """The reply to the assistant's question, or None when `text` is not an answer (the message carries on to the other handlers)."""
    tail = settings.address_tail()
    if CANCEL.match(text):
        _pending.pop(session_id, None)
        return f"Alright{tail}. Nothing changed."
    if is_activation(text) or any(c.match(text) for c in _patterns().all):
        _pending.pop(session_id, None)
        return None
    if tasks_off:
        _pending.pop(session_id, None)
        return f"Tasks are switched off{tail}."
    kind = pend["kind"]
    if kind == "add":
        line = await _add(text)
        if line is None:
            return f"What is the task{tail}?"
        _pending.pop(session_id, None)
        return line
    if kind == "edit_to":
        _pending.pop(session_id, None)
        return await _edit(pend["task"], text)
    tasks = _open_tasks()
    if kind == "edit":
        task, extra = _split_edit_answer(tasks, text)  # extra: what it becomes, or the line to say when no task was found
    else:
        task, extra = _pick(tasks, text)
    if task is None:  # that could not be used: one more try, then the question is dropped
        pend["tries"] += 1
        if pend["tries"] >= 2:
            _pending.pop(session_id, None)
            return f"I couldn't tell which task{tail}. Nothing changed."
        pend["at"] = time.time()
        return extra or f"I can't find that task{tail}. Which one?"
    if kind == "delete":
        _pending.pop(session_id, None)
        return await _delete(task)
    if not extra:  # a task named but not what it becomes
        pend.update(kind="edit_to", task=task, at=time.time())
        return f"{task}. Change it to what{tail}?"
    _pending.pop(session_id, None)
    return await _edit(task, extra)


async def task_voice_reply(text, session_id=""):
    """The spoken line when `text` is a task command or the answer to the assistant's question, else None (the message carries on
    to the other handlers)."""
    global _last_deleted
    try:
        cmd = _patterns()
        tail = settings.address_tail()
        pend = _pending.get(session_id)
        if pend and time.time() - pend["at"] > PENDING_SECONDS:
            _pending.pop(session_id, None)
            pend = None
        if pend:
            line = await _answer(session_id, pend, text, HIDE_TASKS or not settings.TASKS_DIR)
            if line is not None:
                return line
        if not any(c.match(text) for c in cmd.all):
            return None
        undo = cmd.undo.match(text)
        if undo and (not _last_deleted or time.time() - _last_deleted[3] > UNDO_SECONDS):
            _last_deleted = None
            return None  # nothing deleted by voice lately: "undo" may mean something else
        if HIDE_TASKS or not settings.TASKS_DIR:
            return f"Tasks are switched off{tail}."
        if undo:
            undone = _last_deleted
            task, index, left, _when = undone
            # forgotten only once it is back: cut off before that, "undo that" can be said again
            already = (await asyncio.to_thread(refresh_tasks)).count(task) > left  # the page's Undo button put it back
            if not already:
                await asyncio.to_thread(restore_task_sync, task, index)
            if _last_deleted is undone:
                _last_deleted = None
            if already:
                return f"{task} is already back{tail}."
            await asyncio.to_thread(refresh_tasks)
            return f"Restored: {task}."

        if cmd.add_ask.match(text) or cmd.add_ask2.match(text):
            _pending[session_id] = {"kind": "add", "task": "", "at": time.time(), "tries": 0}
            return f"Yes{tail}. What is the task?"
        for ask, kind, line in (
            (cmd.edit_ask, "edit", f"Yes{tail}. Which task, and to what?"),
            (cmd.delete_ask, "delete", f"Yes{tail}. Which one?"),
        ):
            if ask.match(text):
                if not _open_tasks():
                    return f"There are no open tasks{tail}."
                _pending[session_id] = {"kind": kind, "task": "", "at": time.time(), "tries": 0}
                return line

        for pattern in (cmd.add_list, cmd.remind, cmd.add):
            m = pattern.match(text)
            if m:
                said = _LEADING_TASK.sub("", m.group(1)) if pattern is cmd.add_list else m.group(1)
                return await _add(said)

        tasks = _open_tasks()
        if not tasks:
            return f"There are no open tasks{tail}."
        edit = cmd.edit.match(text)
        if edit:
            task, problem = _pick(tasks, edit.group(1))
            if problem:
                return problem
            return await _edit(task, edit.group(2)) if task else None
        task, problem = _pick(tasks, cmd.delete.match(text).group(1))
        if problem:
            return problem
        return await _delete(task) if task else None
    except OSError as e:
        print(f"  Tasks file error: {type(e).__name__}", flush=True)
        return f"I couldn't change the task list{settings.address_tail()}."
