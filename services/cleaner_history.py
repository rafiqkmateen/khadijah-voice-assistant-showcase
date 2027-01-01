"""The record of what the Storage cleaner removed (R-STO-14 to R-STO-16, CL-399).

services/cleaner.py hands each finished item over; the Storage card reads the record through
routes/maintenance.py. A row holds the clean's id, the time, the kind of item, how many went and
stayed, and the bytes freed: never a file name or a path. It is a list only; nothing can be brought
back from it.

A record that cannot be read or saved never stops or changes a clean. One that is held by another
program is left alone. A damaged one is renamed beside itself, never deleted, and a new one starts.
Only the cleaner writes here, one clean at a time (its `busy` lock)."""

import json
import logging
import os
import secrets
from datetime import datetime

import settings
from util import jsonfile
from util.logutil import warn_once

log = logging.getLogger("assistant.cleaner")

HISTORY_FILE = os.path.join(settings.DATA_DIR, "cleaner-history.json")
KEEP_ROWS = 1000
SHOW_CLEANS = 20
UNREADABLE = "The record could not be read."
# These two are listed in the preview by file name, so the record gives them a fixed word instead.
FIXED_KINDS = {"file": "Crash dump", "lnk": "Broken shortcut"}
TEXTS = ("clean", "at", "kind")
NUMBERS = ("removed", "left", "bytes")


class DamagedRecord(ValueError):
    """The record can be read, but it is not a list of whole rows."""


def _is_row(row):
    """Tell whether this is a whole row: three texts, the time a real one, and three counts."""
    if not isinstance(row, dict):
        return False
    if not all(isinstance(row.get(name), str) for name in TEXTS):
        return False
    if not all(type(row.get(name)) is int and row[name] >= 0 for name in NUMBERS):
        return False
    try:
        datetime.fromisoformat(row["at"])
    except ValueError:
        return False
    return True


def _read():
    """Return the rows, oldest first; [] when there is no record yet. Changes nothing.

    Raises DamagedRecord for a file that is not a record, and OSError for one that is held."""
    try:
        with open(HISTORY_FILE, encoding="utf-8") as f:
            rows = json.load(f)
    except FileNotFoundError:
        return []
    except (ValueError, RecursionError) as e:  # not text, not JSON, or nested too deep
        raise DamagedRecord(type(e).__name__) from e
    if not isinstance(rows, list) or not all(map(_is_row, rows)):
        raise DamagedRecord("not a list of whole rows")
    return rows


def _set_aside():
    """Rename the damaged record beside itself, with the date and time; never over another file."""
    name = f"{HISTORY_FILE}.damaged-{datetime.now():%Y%m%d-%H%M%S}"
    aside, n = name, 1
    while True:
        try:
            os.rename(HISTORY_FILE, aside)  # os.replace would write over an earlier one
            return
        except FileExistsError:
            n += 1
            aside = f"{name}-{n}"


def _read_or_set_aside():
    """Return the earlier rows; a damaged record is set aside and gives []."""
    try:
        return _read()
    except DamagedRecord as e:
        _set_aside()  # when it cannot be renamed this raises, and the file is left alone
        warn_once(log, "reading the cleaner's record; it was set aside", e)
        return []


def _load(tries):
    """Return the earlier rows, trying again for a moment while another program holds the file.

    The same pause as util/jsonfile.py makes when a file cannot be replaced."""
    for attempt in range(tries):
        try:
            return _read_or_set_aside()
        except PermissionError:
            if attempt == tries - 1:
                raise
            jsonfile._pause(jsonfile.REPLACE_PAUSE_SECONDS)


class CleanRecord:
    """The rows of one clean. Neither method ever raises an error of its own into the clean."""

    def __init__(self):
        """Start with nothing to save; the file is not looked at until there is."""
        self._clean = secrets.token_hex(8)
        self._old = None  # the rows of earlier cleans, once the file has been read well
        self._new = []
        self._waiting = False  # there is something the file does not hold yet

    def add(self, item, result):
        """Record one finished item if anything went, and save at once, waiting for nothing."""
        try:
            removed, freed = max(0, result["removed"]), max(0, result["freed"])
            if not removed and not freed:
                return
            self._waiting = True
            self._new.append(
                {
                    "clean": self._clean,
                    "at": datetime.now().isoformat(timespec="seconds"),
                    "kind": FIXED_KINDS.get(item["kind"], item["label"]),
                    "removed": removed,
                    "left": max(0, result["left"]),
                    "bytes": freed,
                }
            )
            self._save(tries=1)
        except Exception as e:  # whatever it is, the clean goes on; the next save takes this row
            warn_once(log, "saving the record of a cleaned item", e)

    def finish(self):
        """Save what is still waiting, with the normal tries. True when nothing is left unsaved."""
        try:
            if self._waiting:
                self._save()
        except Exception as e:  # the clean's own result still stands
            warn_once(log, "saving the record of the clean", e)
        return not self._waiting

    def _save(self, tries=None):
        """Write the earlier rows and this clean's; nothing is written until one good read."""
        if self._old is None:
            self._old = _load(tries or jsonfile.REPLACE_TRIES)
        rows = self._old + self._new
        cut = max(0, len(rows) - KEEP_ROWS)
        # Drop whole cleans, oldest first, so none is shown in part. This one, 500 items at most, fits.
        while 0 < cut < len(self._old) and rows[cut]["clean"] == rows[cut - 1]["clean"]:
            cut += 1
        jsonfile.write_json(HISTORY_FILE, rows[cut:], tries=tries)
        self._waiting = False


def recent():
    """Return the last cleans for the card, newest first, each kind added up. Only reads."""
    try:
        rows = _read()
    except (OSError, DamagedRecord) as e:
        warn_once(log, "showing the cleaner's record", e)
        return {"ok": False, "note": UNREADABLE}
    cleans = {}
    for row in rows:
        clean = cleans.setdefault(row["clean"], {"at": "", "freed": 0, "items": {}})
        clean["at"] = row["at"]  # when its last item was done
        clean["freed"] += row["bytes"]
        empty = {"kind": row["kind"], "removed": 0, "left": 0, "bytes": 0}
        kind = clean["items"].setdefault(row["kind"], empty)
        for name in NUMBERS:
            kind[name] += row[name]
    newest = list(cleans.values())[::-1][:SHOW_CLEANS]
    return {"ok": True, "cleans": [{**c, "items": list(c["items"].values())} for c in newest]}
