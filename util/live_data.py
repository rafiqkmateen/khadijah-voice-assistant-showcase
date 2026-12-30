r"""Where her live data lives: one place every reader and writer asks (Tier 3, layout step F).

Every place is inside the install folder. An older switch, config\live-data.json, could name
another folder. Some parts never followed it, so it would have split her data over two folders:
while that file is there she stops with LiveDataError, and it is never read (CL-392).

Standard library only, so the scheduled-task scripts can carry a twin of it.
"""

import os

SWITCH_NAME = "live-data.json"
SWITCH_PARTS = ("config", SWITCH_NAME)
# Decision 5: data, user-tasks, Missions, logs, sign-ins (.cache), conf, sources, voice sample.
MOVED = (
    "data", "user-tasks", "Missions", "logs", ".cache", "conf", "sources",
    os.path.join("voice", "personal-voice"),
)


class LiveDataError(RuntimeError):
    """The old switch file is there: stop rather than split her data over two folders."""


def root(folder):
    """Return the top folder holding the live data of the install in `folder`: that folder."""
    folder = os.path.abspath(str(folder))
    switch = os.path.join(folder, *SWITCH_PARTS)
    if os.path.lexists(switch):
        raise LiveDataError(f"{switch} is there, but not every part of her follows it, so her "
                            "data would be split over two folders. Her data may sit in the "
                            "folder that file names. Open the file to see which folder, and "
                            "move her data from there into her own folder first. Then take the "
                            "file away and start her again")
    return folder


def place(folder, name):
    """Return where `name` (one of MOVED) lives for the install in `folder` (it need not exist)."""
    name = os.path.normpath(name) if isinstance(name, str) and name else ""
    if name not in MOVED:
        raise ValueError(f"not a live data place: {name!r}")
    return os.path.join(root(folder), name)
