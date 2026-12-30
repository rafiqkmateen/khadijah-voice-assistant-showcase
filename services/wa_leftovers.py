"""Tell the person about a leftover file that keeps a WhatsApp list from being saved (R-WA-27).

A list of names or languages that is not there is not started anew while something named like it
lies beside it, such as a half-written copy: that could be the list itself (services/whatsapp.py).
Nothing can then be saved until the person moves or renames it, so the open page and her log say so
once. Only file names and dates are looked at; nothing is opened, moved or removed.
"""

import asyncio
import logging
import os

import appstate
from services import whatsapp
from util.errors import WS_GONE
from util.jsonfile import beside
from util.logutil import warn_once

log = logging.getLogger("assistant.wa_leftovers")

LOOK_AGAIN_SECONDS = 0.1  # a list that is just being replaced can be gone for an instant
# The page shows a leftover's name whole when it is at most this much longer than the list's own;
# with more the notice could reach an open card (tests/test_wa_leftover_notice_page.py).
LONGEST_ENDING = 30

_AFTER = {  # what goes on by itself once nothing is in the way
    "names": "After that you can set names again.",
    "languages": "After that the next message saves the list.",
}

_said = {}  # path of a list -> the leftover he was told of, until it is out of the way
_logged = {}  # the same for her log, which is told with no page open too


def _in_the_way(path):
    """Return the names of the leftovers beside a list that is not there, the newest first."""

    def changed(name):
        try:
            return os.path.getmtime(os.path.join(os.path.dirname(path), name)), name
        except OSError:  # its date cannot be read: it counts as the oldest
            return 0, name

    return [] if os.path.exists(path) else sorted(beside(path), key=changed, reverse=True)


def _words(which, path, names):
    """Return what he reads: the newest leftover first, then what to do."""
    own = os.path.basename(path)
    if len(names) == 1:
        file, theirs, move = f"{names[0]} is", "it is your list, name it", "move it"
    else:
        file = f"{names[0]} (and {len(names) - 1} more) are"
        theirs, move = "one of them is your list, name that one", "move them all"
    return (
        f"{file} in the way of your WhatsApp list of {which}, in the data folder. "
        f"If {theirs} {own}. If not, {move} to another folder. {_AFTER[which]} "
        "Press RESTART only if the list went missing while the app was running "
        "and you want a new one."
    )


def _short(name, own):
    """Return a leftover's name as the page shows it: a very long one is cut in its middle."""
    most = len(own) + LONGEST_ENDING
    return name if len(name) <= most else f"{name[: most - 16]}...{name[-13:]}"


async def _tell_of(which, path):
    """Say it for one list, once for each leftover: in her log, and on the page once one is open.

    Her log gets the whole name, the page a short one when it is very long.
    """
    names = _in_the_way(path)
    if names and names[0] != _said.get(path):
        await asyncio.sleep(LOOK_AGAIN_SECONDS)
        names = _in_the_way(path)
    if not names:
        _said.pop(path, None)
        _logged.pop(path, None)
        return
    name, detail = names[0], _words(which, path, names)
    if name != _logged.get(path):
        log.warning("[WhatsApp] %s", detail)
        _logged[path] = name
    page = appstate.active_conn
    if name == _said.get(path) or not page:
        return
    shown = _words(which, path, [_short(name, os.path.basename(path)), *names[1:]])
    try:
        await page["ws"].send_json(
            {
                "type": "need_you",
                "site": "WhatsApp",
                "spoken": f"WhatsApp cannot save your list of {which}. "
                "A leftover file is in the way. Its name is on the event line.",
                "detail": shown,
                "whole": True,  # the page wraps this line and cuts nothing more off
            }
        )
        _said[path] = name
    except WS_GONE:  # the page has just gone: it is said to the next one
        pass


async def tell():
    """Look at both lists. It never raises: the message or the answer it follows goes on."""
    for which, path in (("names", whatsapp.WA_CONTACTS), ("languages", whatsapp.WA_LANG)):
        try:
            await _tell_of(which, path)
        except Exception as e:  # boundary: a notice is never worth a message
            warn_once(log, "the notice of a WhatsApp leftover", e)
