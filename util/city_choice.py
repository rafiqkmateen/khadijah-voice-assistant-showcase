"""The rules of the choices saved about films and local news, the "city_record" block.

The block is {id, translate, filter, from, to}; a name that is not there means the usual. The
settings page checks a change with `problems`, and the page and the app both ask `holds` what is in
force, so the two cannot disagree. While the cinema has no record in use, choice_for in
services/cinema.py first sets aside the times and "every showing", which the page then has greyed.
With nothing saved, all comes out as it did before there was anything to choose, but for one thing:
a site in the person's own language is not translated.

The page loads this file by its path alone, so it imports nothing of the project. It is handed a
record (the plain dict services/cinema_record.py gives, or None) and the saved block; it opens and
prints nothing, and raises nothing on an odd value. Which record an `id` means, the finder says.
Its sentences may show a record's own words for its kinds of showing, never the odd value itself.
"""

import re
import unicodedata
from typing import NamedTuple

EVERY = "{every}"  # the saved mark for every showing; no record can hold a word with a brace
EVERY_LABEL = "Every showing"

# why films are not translated
OWN_LANGUAGE = "own language"
CHOSEN = "chosen"

# a language's code: its English name, its own name, and that name typed without accents
LANGUAGES = {
    "de": ("german", "deutsch"),
    "en": ("english",),
    "es": ("spanish", "español", "espanol", "castellano"),
    "fr": ("french", "français", "francais"),
    "it": ("italian", "italiano"),
    "ja": ("japanese", "日本語"),
    "ko": ("korean", "한국어"),
    "nl": ("dutch", "nederlands"),
    "pl": ("polish", "polski"),
    "pt": ("portuguese", "português", "portugues"),
    "sv": ("swedish", "svenska"),
    "tr": ("turkish", "türkçe", "turkce"),
}
CODE_WITH_REGION = re.compile(r"([a-z]{2})[-_](?:[a-z]{2}|[0-9]{3})")
BETWEEN_LANGUAGES = re.compile(r",|/|;|\band\b|\bor\b", re.I)  # where settings.py splits too
CLOCK_24 = re.compile(r"\s*(\d{1,2}):(\d{2})\s*")  # as services/cinema_engine.py reads a time


class Holds(NamedTuple):
    """What is in force for a record and the saved choices."""

    filter: str  # the word the cinema engine looks for, small letters; "" is every showing
    window: tuple | None  # ("18:30", "21:00"), "" for an open end; None is any time
    translate: bool
    why_not: str  # OWN_LANGUAGE or CHOSEN when films are not translated, else ""
    notes: tuple  # plain sentences about saved choices that could not be used


def _text(value):
    """Return a text without the spaces round it, and "" for anything that is not a text."""
    return value.strip() if isinstance(value, str) else ""


def _not_set(value):
    return value is None or (isinstance(value, str) and not value.strip())


def _block(value):
    return value if isinstance(value, dict) else {}


# ---- the kinds of showing ----------------------------------------------------------------------

def kinds(record):
    """Return a record's kinds of showing as (the site's word, the words shown), the mark last."""
    record = _block(record)
    pairs = record.get("filter")
    found = {}
    for pair in pairs if isinstance(pairs, (list, tuple)) else ():
        word, label = map(_text, pair) if _is_pair(pair) else ("", "")
        if word and label:
            first_spelling = found.get(word.lower(), (word,))[0]
            found[word.lower()] = (first_spelling, label)
    word = _text(record.get("format_word"))
    if word and not found:
        found[word.lower()] = (word, word)
    found.pop(EVERY, None)
    return (*found.values(), (EVERY, EVERY_LABEL))


def _is_pair(value):
    return isinstance(value, (list, tuple)) and len(value) == 2


def _engine_word(record, chosen):
    """Return the engine's word for a chosen kind, or None when the record has no such kind."""
    word = _text(chosen).lower()
    if word == EVERY:
        return ""
    return word if word in {site_word.lower() for site_word, _ in kinds(record)} else None


def kind_of(record, word):
    """Return the kind, as `kinds` gives it, of a word in force (`Holds.filter`).

    None when it is none of them: an older typed word need not be one.
    """
    *own, every = kinds(record)
    if word == "":
        return every
    return next((kind for kind in own if kind[0].lower() == _text(word).lower()), None)


def _usual_word(record, by_id, typed):
    """Return the engine's word with no kind chosen: the typed one, else the record's own by id.

    A typed word is taken as it is: it need not be one of the record's kinds.
    """
    if isinstance(typed, str):
        typed = (typed,)
    for word in typed if isinstance(typed, (list, tuple)) else ():
        if _text(word):
            return _text(word).lower()
    return _text(_block(record).get("format_word")).lower() if by_id else ""


# ---- the clock times ---------------------------------------------------------------------------

def window(start, end):
    """Return (the window, what is wrong with it); one of the two is always empty.

    The window is a pair of times such as ("08:05", "21:00"), "" for an open end, or None when
    both ends are open. The rule is that of the cinema engine's clock_window, which takes the pair.
    """
    first, last = _clock_time(start), _clock_time(end)
    for name, found in (("start", first), ("end", last)):
        if found is None:
            return None, f"The {name} time must be a 24-hour clock time such as 18:30, or blank."
    if first and last and last <= first:
        return None, "The end time must be later than the start time, on the same day."
    return ((first, last) if first or last else None), ""


def _clock_time(value):
    """Return a time as "HH:MM", "" for a blank one, and None for what is not a time."""
    if not value or _not_set(value):
        return ""
    match = CLOCK_24.fullmatch(value) if isinstance(value, str) else None
    if not match:
        return None
    hour, minute = int(match.group(1)), int(match.group(2))
    return f"{hour:02d}:{minute:02d}" if hour < 24 and minute < 60 else None


def _saved_times(saved):
    """Return the saved times as they count, a bad one as blank, and the names of the bad ones."""
    saved = _block(saved)
    times = {"from": _clock_time(saved.get("from")), "to": _clock_time(saved.get("to"))}
    bad = [name for name, found in (("start", times["from"]), ("end", times["to"]))
           if found is None]
    return {name: found or "" for name, found in times.items()}, bad


# ---- the person's language ---------------------------------------------------------------------

def first_language(languages):
    """Return the first of the person's languages, a free text or a list; "" when there is none."""
    if isinstance(languages, str):
        languages = BETWEEN_LANGUAGES.split(languages)
    for name in languages if isinstance(languages, (list, tuple)) else ():
        if _text(name):
            return " ".join(name.split())
    return ""


def language_words(site_language):
    """Return the words, in small letters, that mean a record's language; () for one not known.

    A code with a region, such as pt-BR, means it too; those are not listed.
    """
    code = _text(site_language).lower().replace("_", "-").split("-")[0]
    return (code, *LANGUAGES[code]) if code in LANGUAGES else ()


def is_own_language(site_language, languages):
    """Tell whether the person's first language is clearly the site's; when unsure, it is not."""
    typed = unicodedata.normalize("NFC", first_language(languages)).lower()
    region = CODE_WITH_REGION.fullmatch(typed)
    return (region.group(1) if region else typed) in language_words(site_language)


# ---- is a change good, and what holds ----------------------------------------------------------

def chosen_id(saved):
    """Return the id in the saved block as settings.py reads it; "" when no record is chosen."""
    record_id = _block(saved).get("id")
    return "" if record_id is None else str(record_id).strip()


def problems(record, changes, saved=None):
    """Return what is wrong with the changed names of the block, in plain sentences.

    None puts a name back to the usual, and so does a blank kind of showing. The times are judged
    as the pair they will be, with the end that is not changed taken from `saved`, where a bad one
    counts as blank, as in `holds`. With no record only every showing can be chosen. An `id` and
    names not known here are not judged.
    """
    if not isinstance(changes, dict):
        return ["The choices for films and local news could not be read."]
    wrong = []
    translate = changes.get("translate")
    if translate is not None and not isinstance(translate, bool):
        wrong.append("Translating the films must be on or off.")
    chosen = changes.get("filter")
    if not _not_set(chosen) and _engine_word(record, chosen) is None:
        allowed = ", ".join(dict.fromkeys(label for _, label in kinds(record)))
        wrong.append(f"The showings must be one of these: {allowed}." if isinstance(record, dict)
                     else "No city record is in use, so only every showing can be chosen.")
    if "from" in changes or "to" in changes:
        pair = {**_saved_times(saved)[0], **changes}
        problem = window(pair.get("from"), pair.get("to"))[1]
        if problem:
            wrong.append(problem)
    return wrong


def holds(record, by_id, saved, languages, typed=()):
    """Return what is in force, as `Holds`.

    record: the record in use, or None; by_id: whether it was chosen by its id, not found by its
    site. saved: the saved block, or None. languages: the person's, as the settings have them.
    typed: the older "format_word" settings, the one that wins first ("cinema", "cinema_site").
    """
    notes = []
    if saved is not None and not isinstance(saved, dict):
        notes.append("The saved choices for films and local news could not be read, so the usual "
                     "ones are used until you choose again.")
    saved = _block(saved)

    word = None
    if not _not_set(saved.get("filter")):
        word = _engine_word(record, saved["filter"])
        if word is None:
            notes.append(
                "The kind of showing chosen earlier is not one of the choices for this cinema, so "
                "the usual one is used until you choose again in Settings."
                if isinstance(record, dict) else
                "The kind of showing chosen earlier cannot be used, because no city record is in "
                "use for this cinema. The usual one is used instead.")
    if word is None:
        word = _usual_word(record, by_id, typed)

    ends, bad = _saved_times(saved)
    times, problem = window(ends["from"], ends["to"])
    if problem or (bad and times is None):
        notes.append("The times chosen earlier cannot be used, so there is no time limit until "
                     "you set new ones.")
    elif bad:
        good = "end" if bad[0] == "start" else "start"
        notes.append(f"The {bad[0]} time chosen earlier cannot be used, so only the {good} time "
                     f"counts until you set a new {bad[0]} time.")

    translate = saved.get("translate")
    if translate is not None and not isinstance(translate, bool):
        notes.append("The saved choice about translating films could not be read, so the usual "
                     "one is used instead.")
    why_not = CHOSEN if translate is False else ""
    if is_own_language(_block(record).get("site_language"), languages):
        why_not = OWN_LANGUAGE
    return Holds(word, times, not why_not, why_not, tuple(notes))
