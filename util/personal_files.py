"""Put a file into the personal folder: one safe way to fill it.

Safe to run twice: the same file again changes nothing. A different file already there is the
owner's own edit and is kept, never overwritten, unless the caller says replace=True. Standard library only.
"""

import os


def sync(source, target, replace=False):
    """Copy `source` to `target`; return "created", "replaced", "unchanged" or "kept"."""
    source, target = os.fspath(source), os.fspath(target)
    with open(source, "rb") as f:
        data = f.read()
    if os.path.isfile(target):
        with open(target, "rb") as f:
            same = f.read() == data
        if same:
            return "unchanged"
        if not replace:
            return "kept"
        result = "replaced"
    else:
        result = "created"
    os.makedirs(os.path.dirname(os.path.abspath(target)), exist_ok=True)
    temp = target + ".part"
    with open(temp, "wb") as f:
        f.write(data)
    os.replace(temp, target)
    return result
