"""The sports card's and setup's shared request count, hold, waits and saved answers.

One store per install's data folder (setup 1.0.11, R-VLC-14, R-VLC-15): the day's count of
Highlightly requests (by UTC day, counted and saved before a request is sent), the one-hour hold
after a 429 answer or a low remaining-requests header, the refused mark after a 401 or 403, the
5-minute wait of a request that failed, and the saved answers. The app, the setup page and the
typed questions share it: every change is made under a thread lock and a lock file, reading the
files again, changing them and writing them back, so no caller writes over another's count, hold
or saved answer. The lock is never held while a request is out. No key, header or anything made
from a key is ever written. Standard library only; nothing is read or written on import.
"""

import json
import math
import os
import tempfile
import threading
import time
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

DAILY_LIMIT = 90  # requests a UTC day; the free plan allows 100
LOW_REMAINING = 2  # a remaining-requests header at or below this starts the hold
HOLD_SECONDS = 3600
WAIT_SECONDS = 300  # a failed request is not sent again before this
FORGET_SECONDS = 30 * 86400  # saved answers older than this are dropped when saving
LOCK_WAIT_SECONDS = 10
USAGE_FILE = "sports-usage.json"
CACHE_FILE = "sports-cache.json"
LOCK_FILE = "sports.lock"
LOCK_TROUBLE = f"{LOCK_FILE} could not be locked"

_RETRY_TRIES = 50  # a file another handle holds open is tried again this often,
RETRY_PAUSE = 0.01  # this many seconds apart
_LOCK_PAUSE = 0.005
_thread_locks = {}  # data folder -> its thread lock, within this copy of the module
_thread_locks_guard = threading.Lock()


class _Unreadable(Exception):
    """A saved file is there but could not be opened (another handle, a disk fault)."""


def request_name(path, params):
    """Return the name a request is known by: its path and its values, sorted; never the key."""
    return path + "?" + "&".join(f"{k}={params[k]}" for k in sorted(params))


def _utc_now():
    """Return the real time, aware UTC."""
    return datetime.now(timezone.utc)


def _number(value):
    """Return a finite number (not a bool) as a float, else None."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    try:
        value = float(value)
    except OverflowError:  # a whole number too big for a float
        return None
    return value if math.isfinite(value) else None


def _remaining(text):
    """Read the remaining-requests header text as a finite number; None when it is not one."""
    if text is None:
        return None
    try:
        value = float(str(text).strip())
    except (TypeError, ValueError):
        return None
    return value if math.isfinite(value) else None


def _thread_lock(folder):
    """Return this folder's thread lock, made on first use."""
    key = os.path.normcase(os.path.abspath(folder))
    with _thread_locks_guard:
        return _thread_locks.setdefault(key, threading.Lock())


def _try_file_lock(fd):
    """Take the lock file's first byte without waiting; True when taken."""
    os.lseek(fd, 0, os.SEEK_SET)
    if os.name == "nt":
        import msvcrt

        try:
            msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
        except OSError:
            return False
        return True
    import fcntl

    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        return False
    return True


def _free_file_lock(fd):
    """Give the lock file's first byte back."""
    os.lseek(fd, 0, os.SEEK_SET)
    if os.name == "nt":
        import msvcrt

        msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
    else:
        import fcntl

        fcntl.flock(fd, fcntl.LOCK_UN)


def _read(path, strict=False):
    """Read a saved file as a dict; a missing or broken file reads as empty and never raises.

    With `strict`, a file that is there but cannot be opened (after short retries) raises
    _Unreadable, so a change never writes over what it could not read.
    """
    for attempt in range(_RETRY_TRIES):
        try:
            text = Path(path).read_text(encoding="utf-8")
            break
        except (FileNotFoundError, UnicodeDecodeError):  # gone, or not text: broken, so empty
            return {}
        except PermissionError:
            if attempt + 1 < _RETRY_TRIES:
                time.sleep(RETRY_PAUSE)
                continue
            if strict:
                raise _Unreadable(Path(path).name) from None
            return {}
        except OSError:
            if strict:
                raise _Unreadable(Path(path).name) from None
            return {}
    try:
        data = json.loads(text)
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


def _write(path, data):
    """Write a saved file through a temporary file, then replace it. True when it was written.

    On Windows the replace fails while another handle has the file open (a reader outside the
    lock), so it is tried again for a short while before the write counts as failed.
    """
    path = Path(path)
    tmp = None
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=path.parent)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
        for attempt in range(_RETRY_TRIES):
            try:
                os.replace(tmp, path)
                return True
            except PermissionError:
                if attempt + 1 == _RETRY_TRIES:
                    raise
                time.sleep(RETRY_PAUSE)
    except (OSError, TypeError, ValueError):
        if tmp:
            try:
                os.unlink(tmp)
            except OSError:
                pass
        return False
    return False


class SportsStore:
    """The count, hold, refused mark, waits and saved answers of one data folder.

    `folder` is the install's data folder (made on the first write); `now` a zero-argument
    callable giving an aware UTC time, called at each use; `limit` the day's limit, or None for
    the module's DAILY_LIMIT read at each use. With `obey_refused` False a refused key stops
    nothing and is not marked: the request only waits, as any failed one. Nothing is kept in
    memory between calls but `trouble`: every answer comes from the files, so stores made by
    other callers see the same state. `trouble` says why the last change or save failed on the
    files, else "".
    """

    def __init__(self, folder, now=None, limit=None, *, obey_refused=True):
        """Keep the folder, the clock and the options; read and make nothing yet."""
        self.folder = Path(folder)
        self._now = now or _utc_now
        self._limit = limit
        self._obey_refused = obey_refused
        self.trouble = ""

    # ------------------------------------------------------------------ inside

    def _time(self):
        """Return the time now, aware UTC."""
        now = self._now()
        return now.astimezone(timezone.utc) if now.tzinfo else now.replace(tzinfo=timezone.utc)

    def _day_limit(self):
        """Return the day's limit: the one given, else the module's, read now."""
        return DAILY_LIMIT if self._limit is None else self._limit

    @contextmanager
    def _locked(self):
        """Hold this folder's thread lock and lock file; yield True, or False when not taken."""
        deadline = time.monotonic() + LOCK_WAIT_SECONDS
        lock = _thread_lock(self.folder)
        if not lock.acquire(timeout=LOCK_WAIT_SECONDS):
            yield False
            return
        fd = None
        held = False
        try:
            try:
                self.folder.mkdir(parents=True, exist_ok=True)
                fd = os.open(self.folder / LOCK_FILE, os.O_RDWR | os.O_CREAT, 0o644)
                while not (held := _try_file_lock(fd)):
                    if time.monotonic() > deadline:
                        break
                    time.sleep(_LOCK_PAUSE)
            except OSError:
                held = False
            yield held
        finally:
            if fd is not None:
                if held:
                    try:
                        _free_file_lock(fd)
                    except OSError:
                        pass
                os.close(fd)
            lock.release()

    def _usage(self, now, strict=False):
        """Return the usage file's state, tidied: day, count, hold_until, refused, waits."""
        saved = _read(self.folder / USAGE_FILE, strict)
        day = now.strftime("%Y-%m-%d")
        count = saved.get("count") if saved.get("day") == day else 0
        if isinstance(count, bool) or not isinstance(count, int) or count < 0:
            count = 0
        hold = _number(saved.get("hold_until"))
        waits = saved.get("waits") if isinstance(saved.get("waits"), dict) else {}
        end = now.timestamp()  # a wait stamped later than now is a wrong clock's: dropped
        waits = {str(k): v for k, v in waits.items()
                 if _number(v) is not None and end - WAIT_SECONDS < v <= end}
        return {"day": day, "count": count, "hold_until": hold if hold and hold > 0 else 0.0,
                "refused": saved.get("refused") is True, "waits": waits}

    def _change(self, change):
        """Change the usage file under the lock; True when changed and written.

        `change(usage, now)` changes the tidied state in place and returns whether to write.
        """
        self.trouble = ""
        with self._locked() as held:
            if not held:
                self.trouble = LOCK_TROUBLE
                return False
            now = self._time()
            try:
                usage = self._usage(now, strict=True)
            except _Unreadable:
                self.trouble = f"{USAGE_FILE} could not be opened"
                return False
            if not change(usage, now):
                return False
            if not _write(self.folder / USAGE_FILE, usage):
                self.trouble = f"{USAGE_FILE} could not be saved"
                return False
            return True

    def _stop(self, usage, now, name):
        """Return what stops a request now, first that applies; "" when nothing does."""
        if usage["refused"] and self._obey_refused:
            return "refused"
        if now.timestamp() < usage["hold_until"]:
            return "hold"
        if usage["count"] >= self._day_limit():
            return "limit"
        if name in usage["waits"]:
            return "wait"
        return ""

    # ------------------------------------------------------------------ the count

    def take(self, name):
        """Count one request for the UTC day and save the count before it is sent.

        False, counting nothing, when refused, in a hold, at the limit, `name` failed under
        WAIT_SECONDS ago, or the lock or the write failed.
        """
        def change(usage, now):
            if self._stop(usage, now, name):
                return False
            usage["count"] += 1
            return True

        return self._change(change)

    def why_not(self, name):
        """Say what would stop `take(name)` now: "refused", "hold", "limit", "wait" or ""."""
        now = self._time()
        return self._stop(self._usage(now), now, name)

    def waiting(self, name):
        """Tell whether `name` failed under WAIT_SECONDS ago, whatever else would stop it."""
        return name in self._usage(self._time())["waits"]

    def give_back(self):
        """Take one request back out of today's count: it never reached the service."""
        def change(usage, now):
            if usage["count"] <= 0:
                return False
            usage["count"] -= 1
            return True

        self._change(change)

    def answered(self, name, status, remaining=None):
        """Note an answer: a hold, the refused mark, or this request's wait, as it calls for.

        True when it began a hold, or made one longer. A good answer takes no lock.
        `remaining` is the x-ratelimit-requests-remaining header text or None; a text that is
        not a finite number is ignored. A 429, or remaining at LOW_REMAINING or less, holds all
        requests HOLD_SECONDS (a later hold never shortens one); 401 or 403 sets the refused
        mark; any status outside 200-299 starts this request's wait.
        """
        try:
            status = int(status)
        except (TypeError, ValueError):
            status = 0
        left = _remaining(remaining)
        near_limit = status == 429 or (left is not None and left <= LOW_REMAINING)
        good = 200 <= status < 300
        if good and not near_limit:
            self.trouble = ""
            return False
        held = False

        def change(usage, now):
            nonlocal held
            changed = False
            if near_limit:
                until = (now + timedelta(seconds=HOLD_SECONDS)).timestamp()
                if until > usage["hold_until"]:
                    usage["hold_until"] = until
                    held = changed = True
            if status in (401, 403) and self._obey_refused and not usage["refused"]:
                usage["refused"] = changed = True
            if not good:
                usage["waits"][name] = now.timestamp()
                changed = True
            return changed

        return self._change(change) and held

    def failed(self, name):
        """Start this request's wait: no answer, an unreadable one, or one not saved."""
        def change(usage, now):
            usage["waits"][name] = now.timestamp()
            return True

        self._change(change)

    def clear_refused(self):
        """Take the refused mark away: a new key was saved."""
        def change(usage, now):
            if not usage["refused"]:
                return False
            usage["refused"] = False
            return True

        self._change(change)

    def usage(self):
        """Return {"day", "count", "hold_until", "refused"}: today's UTC day and its state."""
        usage = self._usage(self._time())
        return {k: usage[k] for k in ("day", "count", "hold_until", "refused")}

    # ------------------------------------------------------------------ saved answers

    def saved(self, kind, name):
        """Return one saved entry (stamped "t", epoch seconds), or None."""
        part = _read(self.folder / CACHE_FILE).get(kind)
        entry = part.get(name) if isinstance(part, dict) else None
        if isinstance(entry, dict) and _number(entry.get("t")) is not None:
            return entry
        return None

    def save(self, kind, name, entry):
        """Save one entry stamped with the time now; drop entries older than FORGET_SECONDS.

        Read and written under the lock, so no other caller's entry is lost. Returns the stored
        entry, or None when it was not written.
        """
        self.trouble = ""
        with self._locked() as held:
            if not held:
                self.trouble = LOCK_TROUBLE
                return None
            now = self._time()
            try:
                cache = _read(self.folder / CACHE_FILE, strict=True)
            except _Unreadable:
                self.trouble = f"{CACHE_FILE} could not be opened"
                return None
            cutoff = now.timestamp() - FORGET_SECONDS
            kept = {}
            for part, entries in cache.items():
                if not isinstance(entries, dict):
                    continue
                kept[part] = {k: v for k, v in entries.items()
                              if isinstance(v, dict) and _number(v.get("t")) is not None
                              and v["t"] >= cutoff}
            stored = dict(entry, t=now.timestamp())
            kept.setdefault(kind, {})[name] = stored
            if not _write(self.folder / CACHE_FILE, kept):
                self.trouble = f"{CACHE_FILE} could not be saved"
                return None
            return stored
