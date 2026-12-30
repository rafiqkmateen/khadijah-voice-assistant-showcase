r"""The choices about films and local news on the page: the "city_record" block of the settings.

What the page is told (`for_catalog`), the check of what it sends (`check`) and laying a good
change into the settings (`lay_in`), one copy for the public page and the owner's. The page sends
only what changed; a null puts a name back to the usual.

The records are read by the served program's own finder (services\city_records.py) and the rules
of the choice are this program's util\city_choice.py. Both are loaded only when asked: before an
install Setup carries only a few of the app's files, and then the page shows none of this. With
the files there, a fault is told, and the page says so in one plain line.
Nothing here opens a page or writes a file, and no sentence holds a path or an odd value.
"""

import json
import os
import re

import first_run
import personal_path
from setup_page import program_import

from .choices_text import plain_text

SETTING = "city_record"
NAMES = ("id", "translate", "filter", "from", "to")
FINDER_FILES = ("util/__init__.py", "util/personal.py", "services/city_records.py",
                "services/cinema_record.py")
WEB_ADDRESS = re.compile(r"https?://\S+")  # what settings.py takes for a saved address

NOT_READ = "The choices for films and local news could not be read."
NO_LIST = "The city records could not be read, so none can be picked just now."
NOT_NOW = ("The choices for films and local news could not be saved just now, so they stay as "
           "they were.")
RECORD_STAYS = ("The city record you picked cannot be used, so the record and the showings stay "
                "as they were.")
SHOWINGS_STAY = ("The city record cannot be read, so the showings you picked could not be "
                 "checked and stay as they were.")


class _Unusable(Exception):
    """The record or the finder is there and cannot be read."""


# ---- what the page is told ---------------------------------------------------------------------

def for_catalog(folder):
    """Return what the page draws the controls from, None when they are hidden, or a fault.

    Hidden when a file of the finder or of the rules is not there, or there are no records: there
    is nothing to choose then. {"fault": True} when something is there and fails: the page says so
    in one plain line. A record or a folder that cannot be used is told in "note", one sentence.
    """
    try:
        return _told(folder)
    except Exception:  # boundary: a fault here costs these controls, never the whole page
        return {"fault": True}


def _told(folder):
    try:
        rules = _rules()
    except FileNotFoundError:  # before an install only a few of the app's files are there
        return None
    finder = _finder(folder)
    if finder is None:
        if all(os.path.isfile(os.path.join(folder, name)) for name in FINDER_FILES):
            raise _Unusable  # it is there and does not load
        return None
    entries, note = _listed(finder, folder)
    if entries is None:
        return None
    settings = _saved_settings(folder)
    saved, languages = settings.get(SETTING), settings.get("user_languages")
    address, chosen = _address(settings), rules.chosen_id(saved)
    typed = tuple(_part(settings, name).get("format_word") for name in ("cinema", "cinema_site"))

    def in_force(record, by_id, block=None):
        return rules.holds(record, by_id, block, languages, typed)

    by_site, why_none = _in_use(finder, folder, "", address)
    found, why_not = _in_use(finder, folder, chosen, address) if chosen else (by_site, why_none)
    record = found.record if found else None
    if saved is not None and not isinstance(saved, dict):
        why_not = why_not or in_force(record, bool(chosen), saved).notes[0]
    return {
        "records": [_record_told(rules, finder, entry, in_force, languages) for entry in entries],
        "saved": _saved_told(rules, finder, [record, *(entry.record for entry in entries)],
                             saved),
        "in_use": by_site.id if by_site else "",
        "city": (plain_text(_part(settings, "location").get("city"))
                 or plain_text(_part(settings, "cinema").get("city")) or ""),
        "cinema_host": finder.site_host(address),
        "coming_soon_host": finder.site_host(_soon_address(settings)),
        "note": note or why_not,
    }


def _listed(finder, folder):
    """Return (the records, why they cannot be listed); None for them when there are none."""
    try:
        places = finder.folders(folder)
        if not any(os.path.isdir(place) for place in places):
            return None, ""
        return finder.listing(*places) or None, ""
    except finder.RecordError:
        return [], NO_LIST


def _record_told(rules, finder, entry, in_force, languages):
    """Return one record for the page; a broken one has only its id, whose it is and why."""
    record = entry.record or {}
    city, language = record.get("city", ""), record.get("site_language")

    def usual(by_id):
        return _kind_word(rules, record, in_force(record, by_id).filter) if record else None

    return {
        "id": entry.id, "own": entry.own, "city": city,
        "name": city or record.get("chain_name") or entry.id,
        "host": finder.site_host(record.get("site_url")),
        "kinds": [list(kind) for kind in rules.kinds(record)] if record else [],
        "usual": usual(True), "usual_by_site": usual(False),
        "own_words": list(rules.language_words(language)),
        "own_now": rules.is_own_language(language, languages),
        "cinema_page": bool(city and record.get("site_url")),  # as settings.py: a city's own page
        "problem": entry.problem,
    }


def _saved_told(rules, finder, records, saved):
    """Return the five saved names, an odd one left empty and marked.

    records: the one in use, then every listed one. Saved showings are odd only when none of them
    has such a kind: the page may show another record next.
    """
    chosen = rules.chosen_id(saved)
    saved = saved if isinstance(saved, dict) else {}
    odd_id = bool(chosen) and not finder.ID.fullmatch(chosen)
    word = saved.get("filter")
    with_it = [record for record in records if not rules.problems(record, {"filter": word})]
    told = {
        "id": "" if odd_id else chosen, "id_odd": odd_id,
        "translate": saved["translate"] if isinstance(saved.get("translate"), bool) else None,
        "filter": (_showings(rules, with_it[0], word) or "") if with_it else "",
        "filter_odd": not with_it,
    }
    for name in ("from", "to"):
        told[name] = _clock(rules, saved.get(name)) or ""
        told[f"{name}_bad"] = bool(rules.window(saved.get(name), "")[1])
    return told


def _in_use(finder, folder, record_id, address):
    """Return (the record the app uses for this id and address, why it cannot be used)."""
    try:
        return finder.for_page(*finder.folders(folder), record_id, address), ""
    except finder.RecordError as why:
        return None, finder.unusable_note(why)


def _kind_word(rules, record, word):
    """Return the site's word of the kind in force; None for an older typed word that is none."""
    kind = rules.kind_of(record, word)
    return kind[0] if kind else None


# ---- what the page sends -----------------------------------------------------------------------

def check(folder, sent, settings=None, typed=""):
    """Check the city part of a Save; return (problems, notes, change).

    sent: what the page sent, None or {} when nothing was changed: then nothing is loaded.
    settings: the settings the change is laid over, the saved ones when None. typed: the cinema's
    address in the same Save, which counts before the saved one. A problem means nothing at all
    may be saved; a note says what stays as it was while the rest is saved. `change` is for
    `lay_in`: each name with its value, None to take it away.
    """
    if sent is None or sent == {}:
        return [], [], {}
    if not isinstance(sent, dict):
        return [NOT_READ], [], {}
    change = {name: sent[name] for name in NAMES if name in sent}
    if not change:
        return [], [], {}
    try:
        return checked_change(folder, change,
                        _saved_settings(folder) if settings is None else settings, typed)
    except Exception:  # boundary: a missing or broken file of the app never stops a Save
        return [], [NOT_NOW], {}


def checked_change(folder, change, settings, typed):
    """Return (problems, notes, values) for a change; check() is the guarded way in."""
    rules, finder = _rules(), _finder(folder)
    saved, notes = settings.get(SETTING), []
    address, old = _address(settings, typed), rules.chosen_id(saved)

    def record_of(record_id):
        if finder is None:
            raise _Unusable
        try:
            found = finder.for_page(*finder.folders(folder), record_id, address)
        except finder.RecordError:
            raise _Unusable from None
        return found.record if found else None

    if "id" in change:
        notes += _settle_id(change, old, record_of)
    record = None
    if rules.problems(None, {"filter": change.get("filter")}):  # only its record can judge it
        try:
            record = record_of((change["id"] or "") if "id" in change else old)
        except _Unusable:
            del change["filter"]
            notes.append(SHOWINGS_STAY)
    problems = rules.problems(record, change, saved)
    if problems:
        return problems, notes, {}
    plain = {"filter": lambda value: _showings(rules, record, value),
             "from": lambda value: _clock(rules, value), "to": lambda value: _clock(rules, value)}
    return [], notes, {name: plain[name](value) if name in plain else value
                       for name, value in change.items()}


def _settle_id(change, old, record_of):
    """Keep `id` in the change only when it is a new record that can be used; return the notes.

    A new record takes the saved showings away unless some were sent with it. With one that cannot
    be used go the showings meant for it.
    """
    new = change.pop("id")
    new = "" if new is None else new.strip() if isinstance(new, str) else None
    if new == old:
        return []
    try:
        if new is None:  # not a text
            raise _Unusable
        if new:
            record_of(new)
    except _Unusable:
        change.pop("filter", None)
        return [RECORD_STAYS]
    change["id"] = new or None
    change.setdefault("filter", None)
    return []


def _showings(rules, record, value):
    """Return a good kind of showing as the record writes it, or the mark; None for a blank one."""
    if value is None or not value.strip():
        return None
    return _kind_word(rules, record, value) or rules.EVERY


def _clock(rules, value):
    """Return a time as "HH:MM"; None for a blank one or one that is no time."""
    pair = rules.window(value, "")[0]
    return pair[0] if pair else None


def lay_in(settings, change):
    """Lay a checked change into the settings; return whether anything there is different now.

    Only the names in the change are touched, and a block left empty is taken away. A saved value
    that is no block is replaced.
    """
    if not change:
        return False
    old = settings.get(SETTING)
    block = dict(old) if isinstance(old, dict) else {}
    for name, value in change.items():
        if value is None:
            block.pop(name, None)
        else:
            block[name] = value
    if not block:
        return settings.pop(SETTING, None) is not None
    if json.dumps(block) == json.dumps(old):  # as text: Python calls 0 and false equal
        return False
    settings[SETTING] = block
    return True


# ---- the program's files and the saved settings ------------------------------------------------

def _rules():
    """Load the rules of the choice, this program's own util/city_choice.py."""
    return personal_path.load_util("assistant_city_choice", "city_choice.py")


def _finder(folder):
    """Load the finder of the program in `folder`; None when it has none that loads."""
    return program_import.load(folder, "services.city_records", FINDER_FILES)


def _saved_settings(folder):
    """Return the settings saved for the program in `folder`; {} when they cannot be read."""
    try:
        settings = first_run.load_json(personal_path.settings_path(folder), {})
    except (OSError, ValueError, personal_path.PersonalError):
        return {}
    return settings if isinstance(settings, dict) else {}


def _part(settings, name):
    part = settings.get(name)
    return part if isinstance(part, dict) else {}


def _address(settings, typed=""):
    """Return the cinema page the app reads: the one typed now, Setup's, else the chain's."""
    return _first_address(typed, _part(settings, "cinema").get("theater_url"),
                          _part(settings, "cinema_site").get("showings_url"))


def _soon_address(settings):
    """Return the saved Coming Soon page: the chain's, else Setup's, as settings.py takes it."""
    return _first_address(*(_part(settings, name).get("coming_soon_url")
                            for name in ("cinema_site", "cinema")))


def _first_address(*values):
    """Return the first of these that is a web address; "" when none is."""
    for address in values:
        address = address.strip() if isinstance(address, str) else ""
        if WEB_ADDRESS.fullmatch(address):
            return address
    return ""
