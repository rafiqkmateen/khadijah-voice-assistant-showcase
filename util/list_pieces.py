"""A list kept in the credential store in pieces, when its line is too long for one entry.

The first piece is under the list's name, the rest under "name.2", "name.3" and so on, read in
order until one is missing. Each piece holds whole entries. util/config_loader.py uses this for a
line typed into set_key.py, and Setup's helper (settings_page/helpers/setup_key_store.py) loads it
by its path. So it imports nothing, and is handed the store's own read, write and remove.
"""

PIECE_SIZE = 1000  # characters in one piece; a Windows entry holds about 1280
PIECES_MAX = 50  # pieces at most


class EarlierLineLostError(Exception):
    """A refused save whose earlier line could not be put back whole."""


class NewLinePartlyStoredError(EarlierLineLostError):
    """A refused save with no earlier line, whose own first pieces could not be taken out again."""


def entry_name(name, number):
    """Return the store's name for piece `number` of the list, counted from 1."""
    return f"{name}.{number}" if number > 1 else name


def split_entries(entries):
    """Group entries, in order, so that each group joined by ", " fits one piece.

    An entry longer than a piece is a group of its own: the caller decides what to do with it.
    """
    groups, size = [], 0
    for entry in entries:
        if groups and size + 2 + len(entry) <= PIECE_SIZE:
            groups[-1].append(entry)
            size += 2 + len(entry)
        else:
            groups.append([entry])
            size = len(entry)
    return groups


def save_pieces(name, pieces, read, write, remove):
    """Save `pieces` in place of the line saved under `name`: all of it, or nothing changes.

    read(entry) returns a text or None; write(entry, text) and remove(entry) change the store. When
    the store refuses a change, the earlier line is put back and the store's own error is raised;
    when that fails too, EarlierLineLostError says so, or NewLinePartlyStoredError when there was
    no earlier line. No error holds what was saved or typed.
    """
    new = {entry_name(name, number): piece for number, piece in enumerate(pieces, 1)}
    earlier = {entry: read(entry) for entry in new}
    left_over = {}  # pieces of an earlier, longer line: they would be read back with the new one
    for number in range(len(pieces) + 1, PIECES_MAX + 1):
        entry = entry_name(name, number)
        text = read(entry)
        if not text:
            break
        left_over[entry] = text
    _swap(name, new, left_over, earlier, read, write, remove)


def save_big(name, value, read, write, remove):
    """Save one long text under `name`, or change nothing (errors as in save_pieces).

    `name` holds how many pieces there are, "name.1", "name.2" ... hold the text. Pieces of an
    earlier, longer text are removed last; one that will not go is never read back, so it stays.
    """
    pieces = [value[i:i + PIECE_SIZE] for i in range(0, len(value), PIECE_SIZE)] or [""]
    new = {f"{name}.{number}": piece for number, piece in enumerate(pieces, 1)}
    new[name] = str(len(pieces))  # the count goes in last
    earlier = {entry: read(entry) for entry in new}
    _swap(name, new, {}, earlier, read, write, remove)
    count = earlier[name] or ""
    for number in range(len(pieces) + 1, (int(count) if count.isdigit() else 0) + 1):
        try:
            remove(f"{name}.{number}")
        except Exception:  # boundary: an old piece already gone, or one the store keeps
            pass


def _swap(name, new, left_over, earlier, read, write, remove):
    """Write `new` and remove `left_over`; when the store refuses, put `earlier` back."""
    try:
        for entry, piece in new.items():
            write(entry, piece)
        for entry in left_over:
            remove(entry)
    except Exception as refused:  # whatever error the store has: Windows raises its own kind
        earlier.update(left_over)
        lost = [entry for entry, text in earlier.items()
                if not _put_back(entry, text, read, write, remove)]
        if lost and not any(earlier.values()):
            raise NewLinePartlyStoredError(
                f"the credential store refused {name}, and may now hold only a part of what was "
                "typed: it must be typed again") from refused
        if lost:
            raise EarlierLineLostError(
                f"the credential store refused {name}, and what was saved there before could "
                "not be put back whole: it must be typed again") from refused
        raise


def _put_back(entry, text, read, write, remove):
    """Make one entry hold `text` again (None: nothing there); tell whether it does."""
    try:
        if read(entry) != text:
            if text is None:
                remove(entry)
            else:
                write(entry, text)
        return read(entry) == text
    except Exception:  # boundary: a store that refuses this too; save_pieces says it
        return False
