"""Read what the finished-demo checks look at: a video's details, and a saved JSON file.

Used by ``check_khadijah_demo2.py`` and ``check_netdoctor_demo.py``, which run from this folder.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path


def probe(path: Path) -> dict:
    """Return ffprobe's streams and format for a file."""
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    return json.loads(out)


def read_json(path: Path) -> dict | None:
    """Read a JSON file, or None when it is missing or damaged."""
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return None
