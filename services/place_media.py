"""The pictures Setup made for the home page: each place's loop, its name, and the photo.

Setup's media step (settings_page/helpers/process_media.py) writes the files into the media folder
and records them in config.json as "backdrops" {place: {"kind", "file", "title"}} and
"assistant_photo" {"file"}. Only what is really in the folder is told to the page.
"""

import os
import re

from services import own_links
from util.home_media import safe_clip_name
from util.plain_text import is_id, plain

LOOP = re.compile(r"media-\d{2}\.mp4")  # the shared loops an earlier Setup made
TITLE_MAX = 60  # letters of a place's own name (Setup's limit too; a test keeps them equal)
# Setup's step holds the same rule, since it runs before the app is there; a test keeps them equal.
PHOTO_FILE = re.compile(r"^assistant-photo\.(jpg|jpeg|png|webp)$")


def _is_there(folder, name):
    return os.path.isfile(os.path.join(folder, name))


def loops(folder):
    """Return the shared loops in the media folder, in name order; [] when there is no folder."""
    try:
        return sorted(n for n in os.listdir(folder) if LOOP.fullmatch(n) and _is_there(folder, n))
    except (TypeError, OSError):
        return []


def _place(key, names):
    """Return a saved place as the page knows it ("own:<name>" for an own section), or "".

    names: the own sections' names on the page, by their saved names; the picture of a section
    that is gone, or has no link to show, is no place.
    """
    if isinstance(key, str) and key.startswith("own:"):
        name = names.get(key[4:])
        return "own:" + name if name else ""
    return key if is_id(key) else ""


def _entries(cfg):
    raw, names = cfg.get("backdrops"), own_links.section_names(cfg)
    return {_place(key, names): entry
            for key, entry in (raw.items() if isinstance(raw, dict) else ())
            if _place(key, names) and isinstance(entry, dict)}


def backdrops(cfg, folder):
    """Return {place: its loop's file name, or "" for plain}.

    A place with no entry, and one whose loop is not in the folder, is left out: it takes its
    turn with the shared loops.
    """
    out = {}
    for place, entry in _entries(cfg).items():
        name = entry.get("file")
        if entry.get("kind") == "plain":
            out[place] = ""
        elif (entry.get("kind") in ("photo", "video") and safe_clip_name(name)
                and _is_there(folder, name)):
            out[place] = name
    return out


def titles(cfg, folder):
    """Return {place: the name the person gave its picture}, only for a loop the page shows."""
    entries = _entries(cfg)
    named = {place: plain(entries[place].get("title"), TITLE_MAX)
             for place, name in backdrops(cfg, folder).items() if name}
    return {place: title for place, title in named.items() if title}


def face_photo(cfg, folder):
    """Return the assistant's photo as "<file>?v=<its time>", or "" when there is none.

    The time makes the browser fetch a replaced photo instead of showing its saved copy.
    """
    entry = cfg.get("assistant_photo")
    name = entry.get("file") if isinstance(entry, dict) else None
    if not (isinstance(name, str) and PHOTO_FILE.fullmatch(name)):
        return ""
    try:
        return f"{name}?v={int(os.path.getmtime(os.path.join(folder, name)))}"
    except OSError:
        return ""
