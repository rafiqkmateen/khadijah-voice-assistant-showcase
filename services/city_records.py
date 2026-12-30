"""The one finder of city records: the folder that ships with the app, and the person's own.

A record is a file `<id>.record`; what it may hold is in services/cinema_record.py. Both folders
are given by the caller, and `folders` names the real two. Nothing is ever made or changed here.

- The person's own record stands in the shipped one's place when both folders hold the same id,
  so an update of the app never replaces it. That holds for a broken one too: the id is listed
  once, with its problem, and the shipped record is never quietly used instead.
- An own record may say `based_on = <shipped id>` and hold only what is its own. It takes one
  step, to a shipped record; the own values win, a repeating name's own list replaces the shipped
  one whole, and the result gets the full check. This is the only place that follows it.
- A file that cannot be used is listed with a plain `problem`: its name and the line, never its
  text. It hides no record with another id.
- A folder that is not there has no records. One that is there and cannot be listed is a
  RecordError from every function here.
- `for_page` says which record a card uses for its own page; every card asks it, so all choose by
  the same rule. A record named by id counts for them all.
- `unusable_note` is the one sentence a card shows when its record cannot be used.
"""

import os
import re
from typing import NamedTuple

from services import cinema_record
from services.cinema_record import RecordError, site_host
from util import personal

FOLDER = "city-records"
ENDING = ".record"
# the names that say which cinema, chain or city it is: never lent to a page that is not theirs
WHOSE = frozenset({"city", "chain_name", "cinema_words", "site_url", "order_url_prefix",
                   "coming_soon_url", "format_word", "filter", "time_zone",
                   "alert_word", "currency_words"})
ID = re.compile(r"[a-z0-9][a-z0-9-]{0,59}")
DEVICES = frozenset({"con", "prn", "aux", "nul"}
                    | {f"{port}{n}" for port in ("com", "lpt") for n in range(10)})


class Entry(NamedTuple):
    """One record file: `record` is None, and `problem` says why, when it cannot be used."""

    id: str
    own: bool
    file: str
    record: dict | None
    problem: str = ""


def unusable_note(why):
    """Return what a card says when its record cannot be used; `why` is the RecordError."""
    return f"The city record cannot be used: {why}."


def folders(program):
    """Return the two record folders of the program in `program`: shipped, then the person's own.

    The own one is beside the settings file, wherever that is. A RecordError when it is not known.
    """
    try:
        settings = personal.settings_path(program)
    except personal.PersonalError:  # its own words name the folder
        raise RecordError("your own folder cannot be found") from None
    return (os.path.join(os.path.abspath(str(program)), FOLDER),
            os.path.join(os.path.dirname(settings), FOLDER))


def listing(shipped, own):
    """Return an Entry for each record file: the own ones first, and each folder by id."""
    mine, ships = _both(shipped, own)
    own_ids = {e.id for e in mine}
    return mine + [e for e in ships if e.id not in own_ids]


def by_id(shipped, own, record_id):
    """Return the record with that id, or None when there is none.

    An odd id, or a record that cannot be used, is a RecordError.
    """
    if not _is_id(record_id):
        raise RecordError("that is not a record id: small letters, digits and - are taken")
    for entry in listing(shipped, own):
        if entry.id == record_id:
            if entry.problem:
                raise RecordError(entry.problem)
            return entry
    return None


def by_host(shipped, own, address):
    """Return the first usable record whose saved site has the host of `address`, or None.

    The own records come first. A shipped record on that host whose place a broken own one has
    taken is a RecordError with that one's problem.
    """
    host = site_host(address)
    return _on_host(*_both(shipped, own), host) if host else None


def for_page(shipped, own, record_id, address):
    """Return the record a card uses for its saved page `address`, or None when there is none.

    With an id only that record counts. With none (blank or None) the page's host decides, and a
    good own record on it is used even when another own one is broken. A RecordError says why a
    record cannot be used: the id is odd, not there or broken, or no good own record is on the
    host and an own one is broken (it may be the one that was meant, so no shipped one is used).
    """
    if record_id:
        found = by_id(shipped, own, record_id)
        if found is None:
            raise RecordError("there is no city record with the id in your settings")
        return found
    mine, ships = _both(shipped, own)
    found = _on_host(mine, ships, site_host(address))
    if found is None or not found.own:
        for entry in mine:
            if entry.problem:
                raise RecordError(entry.problem)
    return found


def part_names(shipped, record_id):
    """Return a shipped record's values without the ones that say whose they are (WHOSE).

    They read a page that no record is for. A RecordError when that record cannot be used.
    """
    found = by_id(shipped, "", record_id)
    if found is None:
        raise RecordError("the city record that ships with the app is missing")
    return {name: value for name, value in found.record.items() if name not in WHOSE}


def _on_host(mine, ships, host):
    for entry in mine:
        if _is_on(entry, host):
            return entry
    own_ones = {e.id: e for e in mine}
    for entry in ships:
        if not _is_on(entry, host):
            continue
        instead = own_ones.get(entry.id)
        if instead is None:
            return entry
        if instead.problem:
            raise RecordError(instead.problem)
    return None


def _is_on(entry, host):
    return bool(host) and not entry.problem and site_host(entry.record.get("site_url")) == host


def _both(shipped, own):
    """Return the own entries and all the shipped ones, each by id."""
    ships = _entries(shipped, False, cinema_record.parse)
    bases = {e.id: e.record for e in ships if not e.problem}
    return _entries(own, True, lambda text: _own_record(text, bases)), ships


def _is_id(text):
    return isinstance(text, str) and bool(ID.fullmatch(text)) and text not in DEVICES


def _files(folder, own):
    """Return the record files in a folder, by id; a folder that is not there has none."""
    if not folder:  # Python would list the current folder
        return []
    try:
        names = os.listdir(folder)
    except FileNotFoundError:
        return []
    except OSError as exc:
        whose = "your own" if own else "the shipped"
        raise RecordError(f"{whose} folder of city records cannot be listed "
                          f"({type(exc).__name__})") from None
    return sorted((n for n in names if n.lower().endswith(ENDING)), key=_stem)


def _stem(name):
    return name[:-len(ENDING)]


def _text(path):
    try:
        with open(path, encoding="utf-8-sig") as f:
            return f.read()
    except UnicodeDecodeError:
        raise RecordError("it is not readable text (UTF-8)") from None
    except OSError as exc:
        raise RecordError(f"it cannot be read ({type(exc).__name__})") from None


def _entries(folder, own, read):
    """Return an Entry for each record file of one folder, `read` turning its text to a record."""
    found = []
    for name in _files(folder, own):
        record, problem = None, ""
        try:
            if not _is_id(_stem(name)):
                raise RecordError("a record's file name takes only small letters, digits and -")
            record = read(_text(os.path.join(folder, name)))
        except RecordError as why:
            problem = f"{name}: {why}"
        # small letters: Windows takes X.record for x.record, so it stands in x's place
        found.append(Entry(_stem(name).lower(), own, name, record, problem))
    return found


def _own_record(text, bases):
    """Return an own record whole: its values on top of the shipped record it is based on."""
    record, base = cinema_record.read_part(text)
    if base:
        base_id, line = base
        if base_id not in bases:
            raise RecordError(f"line {line} (based_on): no usable shipped record has that id")
        shipped = bases[base_id]
        return cinema_record.check({**shipped, **record}, shipped=shipped.keys() - record.keys())
    return cinema_record.check(record)
