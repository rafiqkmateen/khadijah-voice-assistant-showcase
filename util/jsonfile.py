"""Shared file helpers (review #35): one safe writer, one tolerant JSON reader.

A write goes to a fresh temp file of its own (tempfile.mkstemp, beside the target so the final
move stays on one disk), is put on the disk, and is then moved over the target with os.replace,
under a lock for that path. Two writes of the same file at once therefore never share a temp file
or mix their contents, and a write that fails leaves the old file whole and removes its temp file.
The lock covers the write only: a caller that reads, changes and writes back must hold its own lock
around all three (services/missions.py and services/tasks.py do).

Without the step to the disk a power cut could leave the new name over words that never got there.
The move itself is not forced to the disk, so the newest save can still be lost then.

A temp file left by a write that was killed partway is removed by the next write of the same file, once it is
STALE_TEMP_SECONDS old. The move into place is tried again for a moment while another program has the file open
(Windows refuses the move then); the in-process lock cannot stop another program.

A caller that asks for nothing waits for the lock and gets REPLACE_TRIES tries. With `tries=1` nothing is waited for: a
file another thread is writing is refused at once, as one that another program holds."""

import contextlib
import errno
import glob
import json
import os
import tempfile
import threading
import time

_locks = {}  # normalized path -> the lock every write of that file takes
_locks_guard = threading.Lock()  # protects _locks
STALE_TEMP_SECONDS = 3600  # a write takes moments: a temp file this old was left by one that was killed
REPLACE_TRIES = 10  # with REPLACE_PAUSE_SECONDS, about two seconds of waiting for another program to let go
REPLACE_PAUSE_SECONDS = 0.2
_pause = time.sleep  # tests replace this
# A name of this module's own: a test that replaces os.fsync to watch the footage copy
# (services/mission_copy.py) does not also catch the save of a list, and a test that replaces this
# one touches nothing else.
_to_disk = os.fsync


def _path_lock(path):
    """The one lock for this file, made the first time the file is written."""
    key = os.path.normcase(os.path.abspath(path))
    with _locks_guard:
        return _locks.setdefault(key, threading.Lock())


@contextlib.contextmanager
def _locked(path, wait):
    """Hold the lock of this file. Without `wait`, one that another thread holds raises PermissionError at once."""
    lock = _path_lock(path)
    if not lock.acquire(blocking=wait):
        raise PermissionError(errno.EACCES, "another write of it is under way", path)
    try:
        yield
    finally:
        lock.release()


def write_atomic(path, data, mode="w", *, tries=None, **open_args):
    """Write `data` (str for mode "w", bytes for "wb") to a temp file of its own beside `path`, then move it over `path`.

    `tries` is how often the move is tried (None: REPLACE_TRIES); one try waits for nothing, the lock included.
    `open_args` (encoding, newline) are passed to the temp file's open. On any failure the temp file is removed, `path`
    is left as it was, and the error is raised again."""
    folder = os.path.dirname(os.path.abspath(path))
    with _locked(path, wait=tries != 1):
        fd, tmp = tempfile.mkstemp(dir=folder, prefix=os.path.basename(path) + ".", suffix=".tmp")
        try:
            try:
                f = os.fdopen(fd, mode, **open_args)
            except BaseException:
                os.close(fd)
                raise
            with f:
                f.write(data)
                f.flush()
                _to_disk(f.fileno())
            _replace(tmp, path, tries or REPLACE_TRIES)
        except BaseException:
            try:
                os.unlink(tmp)  # closed by now, so Windows lets it go
            except OSError:
                pass
            raise
        _remove_stale_temps(folder, os.path.basename(path))


def _replace(tmp, path, tries):
    """Move `tmp` over `path`, trying again for a moment while another program holds `path` open."""
    for attempt in range(tries):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:
            if attempt == tries - 1:
                raise
            _pause(REPLACE_PAUSE_SECONDS)


def _remove_stale_temps(folder, name):
    """Remove this file's own temp files (name.<random>.tmp) that a killed write left behind long ago."""
    cutoff = time.time() - STALE_TEMP_SECONDS
    try:
        with os.scandir(folder) as entries:
            stale = [
                e.path for e in entries
                if e.name.startswith(name + ".") and e.name.endswith(".tmp") and e.is_file()
                and e.stat().st_mtime < cutoff
            ]  # fmt: skip
    except OSError:
        return
    for leftover in stale:
        try:
            os.unlink(leftover)
        except OSError:
            pass


def beside(path):
    """The names of what lies beside this file and begins as its own name does: a half-written copy, a copy by hand.
    Only names are looked at, nothing is opened; a folder that cannot be listed gives none."""
    own = os.path.basename(path)
    found = glob.glob(glob.escape(os.path.splitext(path)[0]) + "*")
    return sorted(name for name in map(os.path.basename, found) if name.lower() != own.lower())


def read_json(path, default=None):
    """Return the parsed file, or `default` when it is missing, unreadable or not valid JSON."""
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def write_json(path, data, indent=1, tries=None):
    """Write `data` as JSON over `path` through write_atomic (atomic on NTFS and POSIX, one writer at a time).

    `tries` is write_atomic's. The text is made before any file is touched, so data that cannot be saved raises with
    nothing written.
    Raises OSError on a failed write; callers decide whether that is fatal."""
    text = json.dumps(data, indent=indent)
    write_atomic(path, text, "w", tries=tries, encoding="utf-8")
