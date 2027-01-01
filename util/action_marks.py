"""Makes a text from outside safe to put in front of her: no hidden command, no false end line.

She starts an action when her own answer holds a mark such as "[ACTION:OPEN] claude"
(actions/execute.py), and she may repeat what she reads. So notes, web pages and program texts lose
such marks first: "[ACTION:OPEN]" becomes "[OPEN]". Only a mark that names one of her actions is
changed; "[ACTION REQUIRED] pay the bill" stays as it was written. Small letters and spaces inside
a mark count too, which is wider than what she acts on.

Why one pass over the text is enough: a match starts at a "[", holds no other "[", and takes every
"ACTION:" that follows, so "[ACTION:ACTION:OPEN]" goes in one step. The "[" stays, with the
action's name right after it, so nothing before it can join what comes after it into a new mark.
Why it is quick, also on a very long line: a match never reaches past the next "[", so no part is
read again and again.
"""

import re
import unicodedata
from functools import lru_cache


@lru_cache(maxsize=4)
def _mark_pattern(names):
    """The start of a mark, when one of these action names and a "]" follow it."""
    words = "|".join(re.escape(name) for name in sorted(names))
    return re.compile(rf"\[(?:\s*action\s*:)+(?=\s*(?:{words})\s*\])", re.I)


def without_action_marks(text):
    """The text with every mark that names one of her actions made harmless."""
    # Not at the top of the file, so that execute.py is free to load this file at its own top: with
    # both loads at the top, a start that came to this file first would end in an error.
    # The list is read at each call, so an action added to it is cleaned as well.
    from actions import execute  # noqa: PLC0415

    return _as_read(_mark_pattern(frozenset(execute.ALLOWED_ACTIONS)), "[", text)


def without_equals_runs(text):
    """The text with every run of three or more "=" made one.

    Such a run opens and closes what she is given as data. One "=" stays behind, so the two halves
    of a mark that was cut in two by it are never joined."""
    return _as_read(_EQUALS_RUN, "=", text)


_EQUALS_RUN = re.compile(r"={3,}")


def _as_read(pattern, new, text):
    """Replace in the text as it is read, without its invisible (format) characters.

    A text with nothing to replace comes back untouched, so joined emoji stay joined."""
    shown = "".join(c for c in text if unicodedata.category(c) != "Cf")
    cleaned = pattern.sub(new, shown)
    return text if cleaned == shown else cleaned
