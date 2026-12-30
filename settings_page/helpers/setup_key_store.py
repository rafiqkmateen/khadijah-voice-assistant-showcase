"""This install's key store: its name, the keys in it, the calendar links and the key file.

Keys are kept in the Windows credential store under this install's own name (service_name).
A key is never written to a file, a log or a command line. This file is the one part of
Setup that uses the keyring, and it imports no other part of Setup.
"""

import json
import os
import re
import sys
from functools import partial

import personal_path  # util\personal.py

STORE_PREFIX = "PersonalAssistant-"
# The marker an install made by this Setup leaves: its store name, not a secret. An install
# with settings but no marker was made by an earlier Setup, before each copy had its own name.
KEY_STORE_MARKER = os.path.join("data", "key-store-name.txt")


def service_name(folder):
    """Return the install folder's own credential store name (never one shared by two copies).

    The packaged util/config_loader.py and uninstall.ps1 (Get-StoreName) make the same name the
    same way: the folder's full path with A-Z made a-z, then the folder's own letters and
    digits (20 at most) and the first 12 hex digits of that path's SHA-256. Two folders get two
    names, so one copy never reads, overwrites or removes another assistant's keys.
    """
    import hashlib

    path = os.path.abspath(str(folder)).replace("/", "\\").rstrip("\\")
    path = "".join(chr(ord(c) + 32) if "A" <= c <= "Z" else c for c in path)
    leaf = "".join(c for c in path.rsplit("\\", 1)[-1] if c.isascii() and c.isalnum())[:20]
    digest = hashlib.sha256(path.encode("utf-8")).hexdigest()[:12]
    return STORE_PREFIX + (leaf + "-" if leaf else "") + digest


def store_of(folder):
    """Return that install's key store: the one its personal folder chose, else its own name."""
    return personal_path.chosen_store(folder) or service_name(folder)


# the same name the packaged app reads keys from (test mode: with its prefix, as config_loader)
SERVICE_NAME = personal_path.key_service(store_of(personal_path.PROGRAM_ROOT))


def keyring_store(name, value):
    """Keep one key in this install's own credential store (the default way a typed run stores)."""
    import keyring  # the same store util/config_loader.py reads

    keyring.set_password(SERVICE_NAME, name, value)


def secret_saved(name):
    """Tell whether the credential store already holds this key; its value is never kept."""
    import keyring  # the same store util/config_loader.py reads

    try:
        return bool(keyring.get_password(SERVICE_NAME, name))
    except Exception:  # boundary: a store that cannot be read counts as nothing saved
        return False


def secret_reader_for(folder):
    """Return a reader of one key by name from that install folder's own store (R-INS-67).

    Used only to name a backdrop's still with the person's own AI; the value is never kept,
    logged or shown. A Python with no keyring, or a store that cannot be read, gives None.
    """
    store = personal_path.key_service(store_of(folder))

    def read(name):
        try:
            import keyring

            return keyring.get_password(store, name) or None
        except Exception:  # boundary: no keyring or an unreadable store: no saved key
            return None

    return read


def secret_saved_for(folder):
    """Return a check of whether that install folder's own store holds a key (R-INS-49).

    The setup page's first opening runs from a copy outside the install folder, so its own
    SERVICE_NAME is not the install's. A Python with no keyring, or a store that cannot be
    read, counts as nothing saved; a value is never kept.
    """
    store = personal_path.key_service(store_of(folder))

    def saved(name):
        try:
            import keyring  # absent on a clean PC's Python: then nothing is saved anyway

            return bool(keyring.get_password(store, name))
        except Exception:  # boundary: no keyring or an unreadable store: nothing saved
            return False

    return saved


# One credential store entry holds about 1280 characters, so a long line of calendar links is
# saved in pieces of whole links: the first piece under "google_calendar_urls" (where an
# earlier install kept the whole line), the rest under "google_calendar_urls.2", ".3" and so
# on; the app reads them all in order until one is missing (util/config_loader.read_list_secret).
# The splitting and saving are in util/list_pieces.py, loaded only when links are saved, which is
# always after an install. The count below also runs before one, where that file is not there yet,
# so the most pieces it reads is written here too.
LINKS_PIECES_MAX = 50  # list_pieces.PIECES_MAX


def calendar_links_counter(store=None):
    """Return a count of the calendar addresses a store holds (R-INS-56); never an address.

    `store`: the credential store's name (default this copy's own, SERVICE_NAME). The pieces
    are read in order, as the app reads them, and split as store_calendar_links splits them.
    A store that cannot be read counts as none.
    """
    store = store or SERVICE_NAME

    def count():
        try:
            import keyring  # the same store util/config_loader.py reads

            total, number = 0, 1
            while number <= LINKS_PIECES_MAX:
                name = "google_calendar_urls" + (f".{number}" if number > 1 else "")
                piece = keyring.get_password(store, name)
                if not piece:
                    break
                total += len([e for e in piece.replace(",", " ").split() if e.strip("\"'")])
                number += 1
            return total
        except Exception:  # boundary: no keyring or an unreadable store: nothing saved
            return 0

    return count


def store_calendar_links(name, value, print_fn, left_fn=None):
    """Save a line of calendar links in pieces, whole or not at all (util/list_pieces.py).

    A link that does not fit is left out; print_fn is told how many were saved and left out, never
    the links. left_fn(saved, left_out), when given, gets the same two numbers once it is certain
    that not every link was saved; (0, 0) means that no link was typed at all.
    """
    import keyring  # the same store util/config_loader.py reads

    list_pieces = personal_path.load_util("assistant_list_pieces", "list_pieces.py")
    size, most = list_pieces.PIECE_SIZE, list_pieces.PIECES_MAX
    links = [e.strip("\"'") for e in value.replace(",", " ").split()]
    links = [e for e in links if e]
    groups = list_pieces.split_entries([e for e in links if len(e) <= size])[:most]
    if not groups:
        print_fn("None of the calendar links could be saved: each one is too long.")
        if left_fn:
            left_fn(0, len(links))
        return False
    list_pieces.save_pieces(
        name,
        [", ".join(group) for group in groups],
        read=partial(keyring.get_password, SERVICE_NAME),
        write=partial(keyring.set_password, SERVICE_NAME),
        remove=partial(keyring.delete_password, SERVICE_NAME),
    )
    saved = sum(map(len, groups))
    left_out = len(links) - saved
    print_fn(f"Saved {saved} calendar link{'s' if saved != 1 else ''}.")
    if left_out:
        print_fn(f"{left_out} calendar link{'s' if left_out != 1 else ''} could not "
                 f"be saved: a link longer than {size} characters never fits, and at "
                 f"most about {most * 9} links fit in all.")
        if left_fn:
            left_fn(saved, left_out)
    return True


def keyfile_store(name, path, folder):
    """Put a key file's text in the credential store in pieces, as config_loader reads it.

    The file is never copied and its text never shown (util/config_loader.py BIG_SECRETS).
    """
    if folder not in sys.path:
        sys.path.insert(0, folder)
    from util import config_loader

    if getattr(config_loader, "SERVICE_NAME", None) != SERVICE_NAME:
        # another copy's loader (or an earlier one with a shared name): never store through it
        raise RuntimeError("the app's key store is not this install's own")
    with open(path, encoding="utf-8-sig") as f:
        config_loader.store_big_secret(name, f.read())


def earlier_keys_notice(folder):
    """Return what to say once when installing over a copy an earlier Setup made, else "".

    A Setup from before each copy had its own store name kept keys under another name (no
    public release did: 1.0.17, the first, uses PersonalAssistant- names). Nobody can tell whose
    those entries are, so they are never read, copied or deleted: the person types the keys
    again.
    """
    folder = os.path.abspath(folder)
    if not os.path.isfile(personal_path.settings_path(folder)):
        return ""  # a fresh install
    if os.path.isfile(os.path.join(folder, KEY_STORE_MARKER)):
        return ""  # this Setup has run here before
    if personal_path.chosen_store(folder):
        return ""  # its keys stay in the store its owner chose
    return (
        "This assistant was installed over a copy made by an earlier version of Setup. Keys "
        "that version saved must be typed again: this version keeps its keys under its own "
        f"name, {service_name(folder)}, so it never reads or changes another assistant's keys "
        "on this "
        "computer. Any old entries were left in place in Credential Manager (Windows "
        "Credentials); remove them only if no other assistant on this computer uses them.")


def mark_key_store(folder):
    """Leave this install's store name in its data folder, so the notice is said only once.

    One already there is left as it is: it may name the store the program there reads.
    """
    path = os.path.join(folder, KEY_STORE_MARKER)
    if os.path.exists(path):
        return
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(SERVICE_NAME + "\n")


EMAIL_ADDRESS = re.compile(r"[A-Za-z0-9._%+-]{1,128}@[A-Za-z0-9.-]{1,190}\.[A-Za-z]{2,}")


def calendar_share_note(path):
    """Say whom to share the calendar with: the key file's own address, nothing else of it."""
    try:
        with open(path, encoding="utf-8-sig") as f:
            info = json.load(f)
    except (OSError, ValueError):
        info = None
    address = info.get("client_email") if isinstance(info, dict) else None
    if isinstance(address, str) and EMAIL_ADDRESS.fullmatch(address):
        return (f"\nNow share your calendar with {address}\n"
                "In Google Calendar, open your calendar's settings, add that address under "
                "'Share with specific people' and choose 'Make changes to events'.")
    return ("\nNo email address was found in the Google key file, so adding events may not "
            "work. Check that it is the key file Google gave you.")
