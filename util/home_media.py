"""Where the home screen's loops and clips live: one place every reader and writer asks.

data\\config.json may name the folder in "home_media_live_dir" (an absolute path). With no such setting, or one that
is not an absolute path, the folder is home-media inside the install folder, as every public install has it. The old
KHADIJAH_HOME_MEDIA_DIR environment variable is not read here (it belongs to the old app).
"""

import json
import os
import re

from util import personal

SETTING = "home_media_live_dir"
DEFAULT_NAME = "home-media"
# A loop in the clips folder: a plain file name (no folder part), .mp4 or .webm. settings_page\page\k2_page.py
# holds the same rule (SAFE_CLIP); tests\test_clip_names.py keeps the two equal.
SAFE_CLIP = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,100}\.(?:mp4|webm)")


def safe_clip_name(name):
    """True for a plain video file name: letters, digits, dot, dash, underscore; never a path or "..".

    The caller still checks that the file really sits inside the clips folder.
    """
    return isinstance(name, str) and SAFE_CLIP.fullmatch(name) is not None and ".." not in name


def _setting(folder):
    """Return the configured folder from `folder`\\data\\config.json, or ''."""
    try:
        with open(personal.settings_path(folder), encoding="utf-8-sig") as f:
            cfg = json.load(f)
    except (OSError, ValueError, personal.PersonalError):  # the settings reader says why
        return ""
    value = cfg.get(SETTING) if isinstance(cfg, dict) else None
    value = value.strip() if isinstance(value, str) else ""
    return os.path.normpath(value) if value and os.path.isabs(value) else ""


def media_dir(folder):
    """Return the home media folder for the install in `folder` (it need not exist)."""
    folder = os.path.abspath(str(folder))
    return _setting(folder) or os.path.join(folder, DEFAULT_NAME)
