"""How the Mission Planner's import (services/missions.py) moves one photo or film.

What it promises:
- A name already taken is never overwritten: the new file gets " (2)", " (3)", ... instead.
- On one drive a move is a rename. From another drive (a memory card) the file is copied under a
  temporary name, put on the disk, checked for size and given its real name, and only then is the
  original deleted. A cut at any point leaves a whole original, or a whole copy under a real name.
- The original is deleted only while its size and date are those of the film that was copied, and
  only when the copy was just seen at full size. If another film stands there now, or it cannot be
  looked at, it is left alone and the page is told. Between the last look at the original and the
  delete itself nothing can be checked.
- The temporary name belongs to one original. No other file in the mission's folder is touched,
  and no folder is removed but an empty one that the failed move itself made.
- A copy, of this import or left by an earlier one, is removed only when the whole film is seen to
  hold every byte of it and the original still stands unchanged. Any other copy stays where it is,
  and he is told. A temporary name that is taken is stepped over, never written to.

A move that fails raises OSError, and the page shows its words beside the file's name. The mission's
list and all other words for the page are the work of services/missions.py.
"""

import errno
import logging
import os
import re
import shutil
import stat
import time
from contextlib import contextmanager
from typing import NamedTuple

import settings
from util.logutil import warn_once

log = logging.getLogger(__name__)

# What stands at the original's place now, beside the film that was copied.
SAME, GONE, CHANGED, UNREADABLE = "same", "gone", "changed", "unreadable"
_NOW = {
    SAME: "The original still stands.",
    GONE: "The original is gone or out of reach.",  # a drive letter that vanished reads so too
    CHANGED: "Another file stands in the original's place now.",
    UNREADABLE: "The original cannot be read any more.",
}


class Moved(NamedTuple):
    """What became of one file."""

    name: str  # the name it got
    original: str = GONE  # GONE as it should be; CHANGED or UNREADABLE when it was left alone
    leftovers: tuple = ()  # the paths of an earlier import's copies of it that stay


def _free_filename(dest_dir, name):
    """`name`, or `name` with " (2)", " (3)", ... added so an import never overwrites a file already there."""
    if not os.path.exists(os.path.join(dest_dir, name)):
        return name
    stem, ext = os.path.splitext(name)
    n = 2
    while os.path.exists(os.path.join(dest_dir, f"{stem} ({n}){ext}")):
        n += 1
    return f"{stem} ({n}){ext}"


_MOVE_TRIES = 20  # how many fresh names a move tries when each one is taken at the last moment
_HELD_SECONDS = 10  # how long a fresh copy held by another program (a virus scanner) is waited for
_HELD_PAUSE_SECONDS = 0.2
_COMPARE_BYTES = 1024 * 1024  # how much of two files is compared at a time
# The import's own temporary name for a copy that is not finished: it starts with a dot and has no footage ending,
# so nothing lists it, and it holds the original's size and date, so it belongs to that one original.
# When that name is taken, the next copy of the same original gets a number before the ending.
PART = re.compile(
    r"\.(?P<name>.+)\.(?P<size>[0-9]+)-(?P<stamp>-?[0-9]+)"
    r"(?:\.(?P<number>[2-9]|[1-9][0-9]+))?\.part"
)
_PART_NUMBERS = 200  # how many temporary names one original can have


def long_path(path):
    """`path`, asked the way that lets Windows take 260 characters or more when it has as many.

    A temporary name is longer than the real one, so it can pass that limit where the film does not.
    A shorter path, and one on a network share, comes back as it is.
    """
    full = os.path.abspath(path)
    if os.name != "nt" or len(full) < 260 or full.startswith("\\\\"):
        return path
    return "\\\\?\\" + full


def _part_name(name, source, number=1):
    """Temporary name `number` for a copy of the file `name`, whose os.stat result is `source`."""
    extra = "" if number == 1 else f".{number}"
    return f".{name}.{source.st_size}-{source.st_mtime_ns}{extra}.part"


# --- what may be deleted -----------------------------------------------------------------------
def _original_now(src_path, source):
    """Say what stands at `src_path` now, beside the film whose os.stat result was `source`.

    Only "it is not there" counts as gone. One look decides: nothing can change in between.
    """
    try:
        now = os.stat(src_path)
    except FileNotFoundError:
        return GONE
    except OSError as e:
        warn_once(log, "missions look at the original", e)
        return UNREADABLE
    same = (now.st_size, now.st_mtime_ns) == (source.st_size, source.st_mtime_ns)
    return SAME if same else CHANGED


def _begins_with(whole, piece):
    """True when the open file `whole` begins with exactly the bytes of the open file `piece`."""
    whole.seek(0)
    piece.seek(0)
    while True:
        block = piece.read(_COMPARE_BYTES)
        if not block:
            return True
        if whole.read(len(block)) != block:
            return False


def _holds_every_byte(whole_path, piece_path):
    """The same question for two files on disk; False when they cannot be compared."""
    try:
        with open(whole_path, "rb") as whole, open(piece_path, "rb") as piece:
            return _begins_with(whole, piece)
    except OSError as e:
        warn_once(log, "missions compare two copies", e)
        return False


def _remove_copy(copy_path, whole_path, src_path, source):
    """Remove the import's own copy at `copy_path` if nothing is lost with it; True when it went.

    Nothing is lost when the file at `whole_path` holds every byte of it and the original still
    stands unchanged. A failure is logged, never raised.
    """
    if _original_now(src_path, source) != SAME or not _holds_every_byte(whole_path, copy_path):
        return False
    try:
        if not os.access(copy_path, os.W_OK):
            os.chmod(copy_path, stat.S_IREAD | stat.S_IWRITE)
        if _original_now(src_path, source) != SAME:
            return False
        os.remove(copy_path)  # nothing may stand between that last look and this
    except OSError as e:
        warn_once(log, "missions remove a copy", e)
        return False
    return True


# --- the copy under its temporary name ---------------------------------------------------------
def _part_number(entry, name, source):
    """The number in the file name `entry` when it is a temporary name of this original, else 0."""
    part = PART.fullmatch(entry)
    number = int(part["number"] or 1) if part else 0
    ours = os.path.normcase(_part_name(name, source, number))
    return number if os.path.normcase(entry) == ours else 0


def _leftovers(dest_dir, name, source):
    """[(path, size)] of the copies of this original that earlier imports left, by their numbers.

    Raises OSError when one is there and cannot be looked at: it may be the only copy of a film.
    """
    found = []
    path = dest_dir
    try:
        for entry in os.listdir(dest_dir):
            number = _part_number(entry, name, source)
            if not number:
                continue
            path = long_path(os.path.join(dest_dir, entry))
            try:
                look = os.lstat(path)
            except FileNotFoundError:
                continue  # gone since the folder was read
            if stat.S_ISREG(look.st_mode):  # a folder of that name is no copy; its name is taken
                found.append((number, path, look.st_size))
    except OSError as e:
        raise OSError(
            errno.EIO,
            f"{name} was not moved, because what an earlier import left could not be looked at "
            f"({path}). Everything was kept: {e}",
        ) from e
    return [(path, size) for _, path, size in sorted(found)]


def _is_whole_copy(path, src, source):
    """True when the full-size leftover at `path` holds the bytes of the open original `src`.

    It is then on the disk. Raises OSError when the two cannot be compared, because `path` may then
    be the only good copy: both stay.
    """
    try:
        with open(path, "rb") as copy:
            if not _begins_with(src, copy) or copy.tell() != source.st_size:
                return False
        with open(path, "r+b") as copy:  # writable only so that it can be put on the disk
            os.fsync(copy.fileno())
    except OSError as e:
        raise OSError(
            errno.EIO,
            f"The original and a copy from an earlier import ({path}) could not be compared, "
            f"so both were kept: {e}",
        ) from e
    return True


def _new_part(dest_dir, name, source):
    """Make an empty file under the first free temporary name; return (its path, the open file)."""
    taken = {_part_number(entry, name, source) for entry in os.listdir(dest_dir)}
    for number in range(1, _PART_NUMBERS + 1):
        if number in taken:
            continue
        path = long_path(os.path.join(dest_dir, _part_name(name, source, number)))
        try:
            return path, open(path, "xb")  # "x" makes a new file, and never opens an old one
        except FileExistsError:
            continue
    raise OSError(
        errno.EEXIST,
        f"{name} was not moved: all {_PART_NUMBERS} temporary names for its copy are taken in "
        f"{dest_dir}.",
    )


def _fresh_copy(src, src_path, source, dest_dir, name):
    """Copy the open original `src` to a new temporary name in `dest_dir`; return its path.

    If the copy fails, comes up short or cannot be closed, what was copied is removed only when the
    original still holds all of it. If not, it stays, and the error names it.
    """
    src.seek(0)
    part, dest = _new_part(dest_dir, name, source)
    try:
        with dest:  # closing is inside the guard: a close that fails is cleaned up too
            shutil.copyfileobj(src, dest)
            dest.flush()
            # On the disk, not just in memory, before the card's file can be deleted.
            os.fsync(dest.fileno())
            copied = os.fstat(dest.fileno()).st_size
        if copied != source.st_size:
            raise OSError(
                errno.EIO,
                f"The copy has the wrong size ({copied} bytes, not {source.st_size}); "
                "the original was not touched.",
            )
    except BaseException as e:
        if _remove_copy(part, src_path, src_path, source) or not isinstance(e, OSError):
            raise
        now = _NOW[_original_now(src_path, source)]
        raise OSError(
            errno.EIO,
            f"{name} was not moved. {now} What was copied of it was kept as {part}, "
            f"because it may be nowhere else: {e}",
        ) from e
    return part


@contextmanager
def _naming(leftovers):
    """Add the paths of the `leftovers` to an OSError raised inside: they stay, and take room."""
    try:
        yield
    except OSError as e:
        why = str(e.strerror or e)
        paths = [path for path in leftovers if path not in why]
        if not paths:
            raise
        why = f"{why.rstrip('.')}. Kept from an earlier import as well: {', '.join(paths)}"
        raise OSError(e.errno, why) from e


def _check_fresh_copy(src, part, name):
    """Raise OSError unless the fresh copy at `part` holds the bytes of the open original `src`.

    Asked only when full-size copies from earlier imports differ from the original: one of them, or
    the card, then gives wrong bytes. Nothing is removed. The sizes are known to agree.
    """
    try:
        with open(part, "rb") as copy:
            if _begins_with(src, copy):
                return
        why = "the new copy does not match the original"
    except OSError as e:
        why = f"the new copy could not be compared with the original ({e})"
    raise OSError(
        errno.EIO,
        f"{name} was not moved, because {why}. The original was kept, and the new copy {part}.",
    )


def _copy_to_part(src_path, dest_dir, name):
    """Get a whole copy of `src_path` in `dest_dir` under a temporary name.

    Return (its path, the original's os.stat, the paths of the other copies that earlier imports
    left). A whole copy that a cut-off import left is used as it is. The others all stay for now.
    """
    # The original is opened first, so a file already gone leaves no empty copy behind.
    with open(src_path, "rb") as src:
        source = os.fstat(src.fileno())
        leftovers = _leftovers(dest_dir, name, source)
        full_size = [path for path, size in leftovers if size == source.st_size]
        paths = [path for path, _ in leftovers]
        with _naming(paths):
            part = next((path for path in full_size if _is_whole_copy(path, src, source)), None)
            if part is None:
                part = _fresh_copy(src, src_path, source, dest_dir, name)
                if full_size:
                    _check_fresh_copy(src, part, name)
    return part, source, [path for path in paths if path != part]


# --- the real name, and then the delete --------------------------------------------------------
def _give_real_name(part, dest_dir, name, src_path, source):
    """Give the whole copy at `part` its date and a free real name; return its new path.

    When that fails the copy goes, but only if the original still holds all of it. If not, it
    stays under its temporary name, and the error says where.
    """
    try:
        _keep_date(part, source)
        return os.path.join(dest_dir, _to_free_name(part, dest_dir, name, wait=_HELD_SECONDS))
    except BaseException as e:
        if _remove_copy(part, src_path, src_path, source) or not isinstance(e, OSError):
            raise
        now = _NOW[_original_now(src_path, source)]
        raise OSError(errno.EIO, f"{now} Its whole copy was kept as {part}: {e}") from e


def _copy_whole(src_path, dest_dir, name):
    """Move `src_path` into `dest_dir` across drives; return what became of it (Moved).

    The order is what keeps the footage safe: a whole copy under a temporary name, then its real
    name, and only then the original is deleted. A cut at any point leaves a whole original or a
    whole copy under a real name.
    """
    part, source, leftovers = _copy_to_part(src_path, dest_dir, name)
    with _naming(leftovers):
        dest_path = _give_real_name(part, dest_dir, name, src_path, source)
    kept = [path for path in leftovers if not _remove_copy(path, dest_path, src_path, source)]
    with _naming(kept):
        now = _delete_original(src_path, source, dest_path)
    return Moved(os.path.basename(dest_path), now, tuple(kept))


def _has_full_size(path, source):
    """True when a file of the original's size is seen at `path`."""
    try:
        return os.stat(path).st_size == source.st_size
    except OSError as e:
        warn_once(log, "missions look at the copy", e)
        return False


def _copy_lost(src_path, dest_path, now):
    """The OSError for a move whose copy was lost after it got its real name."""
    return OSError(
        errno.EIO,
        f"{os.path.basename(src_path)} was not moved, because its copy {dest_path} is gone, short "
        f"or cannot be read. {_NOW[now]}",
    )


def _delete_original(src_path, source, dest_path):
    """Delete the original, now that its whole copy stands at `dest_path`.

    Return GONE, or CHANGED or UNREADABLE when it was left alone. Raises when the copy is no longer
    there at full size, and when the card refuses the delete: the copy then goes and the original
    stays, one file and never two. The copy goes only if the original still holds all of it. If
    not, a copy of full size stays, and counts as the move.
    """
    made_writable = False
    try:
        now = _original_now(src_path, source)
        # A read-only card file can still be moved, as a rename on one drive moves it.
        if now == SAME and not os.access(src_path, os.W_OK):
            os.chmod(src_path, stat.S_IREAD | stat.S_IWRITE)
            made_writable = True
        if not _has_full_size(dest_path, source):
            raise _copy_lost(src_path, dest_path, now)
        if now == SAME:
            now = _original_now(src_path, source)
            if now == SAME:  # nothing may stand between this last look and the delete
                os.unlink(src_path)
                now = GONE
    except BaseException as e:
        copy_went = _remove_copy(dest_path, src_path, src_path, source)
        now = _original_now(src_path, source)
        if made_writable and now == SAME:
            _read_only_again(src_path)
        if copy_went or not isinstance(e, OSError):
            raise
        if not _has_full_size(dest_path, source):
            raise _copy_lost(src_path, dest_path, now) from e
        warn_once(log, "missions original not deleted after a whole copy", e)
        now = UNREADABLE if now == SAME else now
    if made_writable:
        _read_only_again(dest_path)  # it arrives read-only, as a rename on one drive keeps it
    return now


def _keep_date(dest_path, source):
    """Give the copy the original's file date, because a video's capture time is read from it.

    A drive that refuses the date does not stop the move: the copy is whole, and only its date is new.
    """
    try:
        os.utime(dest_path, ns=(source.st_atime_ns, source.st_mtime_ns))
    except OSError as e:
        warn_once(log, "missions keep file date", e)


def _read_only_again(path):
    """Mark a file read-only again (the card's file, or its copy); a failure here is only logged."""
    try:
        os.chmod(path, stat.S_IREAD)
    except OSError as e:
        warn_once(log, "missions read-only again", e)


def _to_free_name(path, dest_dir, name, wait=0):
    """Rename `path` into `dest_dir` as `name` or a free numbered name; return the name it got.

    Never overwrites: a rename on Windows refuses a taken name, and a name taken at the last moment gets the next
    free number. A file that another program holds is tried again for `wait` seconds.
    """
    taken = 0
    waited = 0
    while taken < _MOVE_TRIES:
        dest_name = _free_filename(dest_dir, name)
        try:
            os.rename(path, os.path.join(dest_dir, dest_name))
            return dest_name
        except FileExistsError:
            taken += 1
        except PermissionError:
            if waited >= wait:
                raise
            time.sleep(_HELD_PAUSE_SECONDS)
            waited += _HELD_PAUSE_SECONDS
    raise OSError(errno.EEXIST, f"No free name was found for {name}.")


def move_file(src_path, dest_dir, name):
    """Move one file into `dest_dir` under `name` or a free numbered name; return a Moved.

    Never overwrites. Raises OSError when the file cannot be moved, and the original is then left where it was.
    """
    try:
        dest_name = _to_free_name(src_path, dest_dir, name)
    except OSError as e:
        if e.errno != errno.EXDEV and getattr(e, "winerror", None) != 17:
            raise
        # another drive, such as the drone's memory card
        return _copy_whole(src_path, dest_dir, name)
    return Moved(dest_name, leftovers=_left_beside(dest_dir, dest_name, name))


def _left_beside(dest_dir, dest_name, name):
    """The paths of earlier copies of a file that was just renamed into `dest_dir`.

    The move is done, so a failure here is only logged: the next look names what it finds.
    """
    try:
        source = os.stat(os.path.join(dest_dir, dest_name))  # a rename keeps the size and the date
        return tuple(path for path, _ in _leftovers(dest_dir, name, source))
    except OSError as e:
        warn_once(log, "missions look for earlier copies", e)
        return ()


def make_folders(dest_dir):
    """Make `dest_dir` as needed; return the folders this call made under the Missions folder, deepest first."""
    inside = os.path.normcase(os.path.abspath(settings.MISSIONS_ROOT)).rstrip(os.sep) + os.sep
    made = []
    here = os.path.abspath(dest_dir)
    # The Missions folder itself, and anything above it, is never listed, so never removed.
    while not os.path.isdir(here) and os.path.normcase(here).startswith(inside):
        made.append(here)
        here = os.path.dirname(here)
    try:
        os.makedirs(dest_dir, exist_ok=True)
    except OSError:
        remove_empty(made)  # a failure partway leaves none of the folders it made
        raise
    return made


def remove_empty(folders):
    """Remove folders a failed move made, deepest first, while each is still empty."""
    for folder in folders:
        if not os.path.isdir(folder):
            continue  # never made (a failure partway), or not a folder: nothing to remove
        try:
            os.rmdir(folder)  # refuses a folder that holds anything
        except OSError:
            return
