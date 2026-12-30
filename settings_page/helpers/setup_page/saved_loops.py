r"""What the installed program says about its clips folder: which it is, and the loops kept in it.

A place can be saved as two loops, "day" and "night", kept in the folder the
installed program plays its clips from. Which folder that is, and which file names count, is the
installed program's own rule (util\home_media.py in the install folder): it is loaded from there,
never copied. Nothing is written into the install folder. An install without that file has no
named clips folder and no day and night pairs to report (item 18).
"""

import os

import personal_path  # beside setup_page: util\personal.py's settings path

from . import program_import

SIDES = ("day", "night")
RULE_FILES = ("util/__init__.py", "util/home_media.py")


def program_rule(folder):
    """Return the install's own util.home_media, or None when it cannot be loaded."""
    return program_import.load(folder, "util.home_media", RULE_FILES)


def _same(one, other):
    return os.path.normcase(os.path.abspath(one)) == os.path.normcase(os.path.abspath(other))


def named_clips_folder(folder):
    r"""Return the clips folder the settings Setup writes name, or None for home-media.

    The program's own rule says where it plays from. That counts only when the program reads
    the same plain settings file Setup does (util\personal.py's settings_path, by personal_path,
    with no personal folder): with a personal settings file Setup's entries are not the
    program's, so nothing in its folder is Setup's to write.
    """
    folder = os.path.abspath(folder)
    rule = program_rule(folder)
    if rule is None:
        return None
    try:
        finder = getattr(rule, "personal", None)  # a program without one reads data\\ only
        if finder is not None and (finder.root(folder) or not _same(
                finder.settings_path(folder), personal_path.settings_path(folder))):
            return None
        clips = rule.media_dir(folder)
        return None if _same(clips, os.path.join(folder, rule.DEFAULT_NAME)) else clips
    except Exception:  # boundary: the program's settings could not be read
        return None


def kept_lights(folder, entry):
    """Return {side: {"kind", "name"}} for each of the entry's day and night loops still kept.

    A loop counts when it is a photo or video whose file passes the program's clip rule and sits
    in the program's clips folder. "name" is the saved value as it is; the caller tidies it.
    {} when none counts or the program's rule cannot be loaded. Odd types never raise.
    """
    if not isinstance(entry, dict) or not any(isinstance(entry.get(s), dict) for s in SIDES):
        return {}
    folder = os.path.abspath(folder)
    rule = program_rule(folder)
    if rule is None:
        return {}
    try:
        clips = rule.media_dir(folder)
    except Exception:  # boundary: the program's settings could not be read
        return {}
    out = {}
    for side in SIDES:
        light = entry.get(side)
        if not isinstance(light, dict) or light.get("kind") not in ("photo", "video"):
            continue
        file = light.get("file")
        if rule.safe_clip_name(file) and os.path.isfile(os.path.join(clips, file)):
            out[side] = {"kind": light["kind"], "name": light.get("name")}
    return out
