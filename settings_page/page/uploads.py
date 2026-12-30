"""What both modes share when a picked file arrives: the name check, room check and chunk reader.

One job: help one file of bytes come in without a mode knowing the other's rules. The mode files
(public_mode.py, owner_mode.py) own what is done with the file.
"""

import shutil

import process_media

from . import choices

SPACE_SPARE = 500 * 1024 ** 2  # free space left on the disk after a file is written
NO_ROOM = {"ok": False, "problem": "There is not enough free space on this computer's disk "
                                   "for that file."}


BAD_FILE = (415, {"ok": False, "problem": "Pick a photo (.jpg, .png, .webp) or a video "
                                          "(.mp4, .mov, .mkv, .webm, .avi, .m4v)."})


def picked(name):
    """Return (clean name, "photo" or "video") for a picked backdrop file, or None when refused."""
    name = choices.clean_text(name, choices.BACKDROP_NAME_MAX)
    kind = process_media.kind_of(name)
    return (name, kind) if name and kind else None


def room_problem(folder, length):
    """Return the (507, reply) to send when the disk holding folder is too full, else None."""
    try:
        free = shutil.disk_usage(folder).free
    except OSError:
        return None
    if free < length + SPACE_SPARE:
        return 507, dict(NO_ROOM)
    return None


def chunks(srv, length, read, size):
    """Yield the file's bytes `size` at a time; a long upload counts as the page being in use."""
    left = length
    while left > 0:
        chunk = read(min(size, left))
        if not chunk:
            raise ConnectionError("the file stopped arriving")
        left -= len(chunk)
        srv.touch()
        yield chunk
