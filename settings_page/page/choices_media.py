"""What the person sends as files: backdrops and their names, the photo, the icon, the voice.

Each is checked from a sent choice set, kept (or dropped) after the settings are saved, and read
back for the page. Only names and yes or no are ever read back, never a recording or its words.
"""

import base64
import binascii
import os
import re

import first_run
import personal_path
import process_media
from setup_page import program_import, saved_loops

from .choices_catalog import (
    APP_ICON_FILE,
    APP_ICONS,
    BACKDROP_CHOICES,
    BACKDROP_NAME_MAX,
    BACKDROP_TITLE_MAX,
    BACKDROP_TOOLS,
    BY_ID,
    PHOTO_CHOICES,
    SECTION_NAME_MAX,
    VOICE_B64_MAX,
    VOICE_FOLDER,
    VOICE_MAX,
    VOICE_WORDS_MAX,
)
from .choices_text import KEY_LOOKS, clean_text, plain_text

# the rows of the Backdrops step that are no section; page.js backdropPlaces has the same names
_FIXED_ROWS = {"home": "Home", "calendar": "Calendar", "tasks": "Tasks", "whatsapp": "WhatsApp"}
OWN_ROW = "a section of your own"  # a row whose name is not said back
NAME_FILES = ("util/__init__.py", "util/plain_text.py", "services/own_links.py")


def backdrop_key_ok(key):
    """Tell whether a text names a place a backdrop can go behind (its form only)."""
    if not isinstance(key, str):
        return False
    if key in ("home",) + BACKDROP_TOOLS or key in BY_ID:
        return True
    name = key[4:] if key.startswith("own:") else None
    return bool(name) and clean_text(name, SECTION_NAME_MAX) == name


def row_name(key, city=""):
    """Return the name of a place's row on the Backdrops step; "" when there is none to say.

    An odd word, a name too long and text shaped like a key are never said back.
    """
    if key in _FIXED_ROWS:
        return _FIXED_ROWS[key]
    if key in BY_ID:
        return BY_ID[key]["name"].replace("{C}", city or "Your city")
    name = clean_text(key[4:], SECTION_NAME_MAX) if key.startswith("own:") else None
    return name if name and not KEY_LOOKS.match(name) else ""


def check_backdrops(raw, sections, own_sections, problems, tools=None, city=""):
    """Return {place: "plain" or "new"} for the places offered; "keep" is left out.

    A tool is offered only while it is ticked (`tools`), as on the page. A refusal names the row
    as the page does (`city`: the picked place's name), R-STP-47.
    """
    if raw is None:
        return {}
    if not isinstance(raw, dict):
        problems.append("The backdrops must be a block of place and choice.")
        return {}
    ticked = [t for t in BACKDROP_TOOLS if (tools or {}).get(t) is True]
    offered = {"home", *ticked, *(s["id"] for s in sections),
               *("own:" + s["name"] for s in own_sections)}
    out = {}
    for key, value in raw.items():
        if key not in offered or not backdrop_key_ok(key):
            problems.append(_no_such_row(row_name(key, city)))
        elif value not in BACKDROP_CHOICES:
            problems.append(f'Backdrop for {row_name(key, city) or OWN_ROW}: pick "Leave it as '
                            'it is", "Plain" or "A photo or video".')
        elif value != "keep":
            out[key] = value
    return out


def _no_such_row(name):
    """Return the refusal of a backdrop for a place that has no row on the page."""
    if not name:
        return ("One backdrop belongs to no row on the page. On the Backdrops step, set the rows "
                'you changed to "Leave it as it is".')
    return (f"Backdrop for {name}: this row belongs to no section or tool you have now. On the "
            'Backdrops step, set it to "Leave it as it is".')


def check_backdrop_titles(raw, sections, own_sections, problems, tools=None):
    """Return {place: name} for the places on the page ("" clears a name), R-INS-67.

    A name is plain text (BACKDROP_TITLE_MAX letters, markup and direction marks taken out). A
    place no longer on the page is left out quietly: its name never stops a save.
    """
    if raw is None:
        return {}
    if not isinstance(raw, dict):
        problems.append("The backdrop names must be a block of place and name.")
        return {}
    ticked = [t for t in BACKDROP_TOOLS if (tools or {}).get(t) is True]
    offered = {"home", *ticked, *(s["id"] for s in sections),
               *("own:" + s["name"] for s in own_sections)}
    out = {}
    for key, value in raw.items():
        if not isinstance(value, str):
            problems.append("A backdrop's name must be words.")
        elif key in offered and backdrop_key_ok(key):
            out[key] = backdrop_title(value)
    return out


def backdrop_title(value):
    """Return a backdrop's name as plain short text ("" for none)."""
    if not isinstance(value, str):
        return ""
    value = re.sub("[\x00-\x1f\x7f\u200b-\u200f\u202a-\u202e\u2066-\u2069<>\"`]", "",
                   value)
    value = " ".join(value.split())[:BACKDROP_TITLE_MAX].strip()
    return "" if KEY_LOOKS.match(value) else value  # a pasted key is never shown on a page


def apply_titles(cfg, clean):
    """Put each kept backdrop's name in cfg (R-INS-67); a new one goes with its file."""
    titles = clean.get("backdrop_titles") or {}
    picks = clean.get("backdrops") or {}
    saved = cfg.get("backdrops") if isinstance(cfg.get("backdrops"), dict) else {}
    for key, title in titles.items():
        entry = saved.get(key)
        if picks.get(key) or not isinstance(entry, dict):
            continue  # plain has no name; a new file's name is kept with the file
        if entry.get("kind") not in ("photo", "video"):
            continue
        entry = dict(entry)
        if title:
            entry["title"] = title
        else:
            entry.pop("title", None)
        saved = dict(saved, **{key: entry})
    if saved:
        cfg["backdrops"] = saved


def check_voice(raw, clean, problems):
    """Return (recording bytes, words) to save, or None; a wrong recording is a problem.

    Taken only when the local voice is picked; it must be a .wav (RIFF/WAVE) of VOICE_MAX bytes
    at most, sent as base64, with the words spoken in it. Neither is ever put in a problem.
    """
    engine = str((clean.get("answers") or {}).get("voice_engine") or "").strip().lower()
    if raw is None or engine not in ("local", "omni"):
        return None
    if not isinstance(raw, dict):
        problems.append("The voice recording could not be read, so nothing was saved.")
        return None
    sample, words = raw.get("sample_b64"), raw.get("words")
    if not isinstance(sample, str) or len(sample) > VOICE_B64_MAX:
        problems.append(f"The voice recording must be {VOICE_MAX // (1024 * 1024)} MB at most, "
                        "so nothing was saved. Record a shorter one.")
        return None
    try:
        recording = base64.b64decode(sample, validate=True)
    except (binascii.Error, ValueError):
        problems.append("The voice recording could not be read, so nothing was saved.")
        return None
    if len(recording) > VOICE_MAX:
        problems.append(f"The voice recording must be {VOICE_MAX // (1024 * 1024)} MB at most, "
                        "so nothing was saved. Record a shorter one.")
        return None
    if len(recording) < 12 or recording[:4] != b"RIFF" or recording[8:12] != b"WAVE":
        problems.append("The voice recording is not a .wav recording, so nothing was saved.")
        return None
    words = clean_text(words, VOICE_WORDS_MAX)
    if not words:
        problems.append("The words spoken in the recording are missing or too long "
                        f"({VOICE_WORDS_MAX} letters at most), so nothing was saved.")
        return None
    return recording, words


def write_voice(folder, recording, words):
    """Write sample.wav and sample.txt together: both are replaced, or neither."""
    voice_dir = os.path.join(folder, VOICE_FOLDER)
    os.makedirs(voice_dir, exist_ok=True)
    pairs = (("sample.wav", recording), ("sample.txt", (words + "\n").encode("utf-8")))
    for name, data in pairs:
        with open(os.path.join(voice_dir, name + ".tmp"), "wb") as f:
            f.write(data)
    for name, _ in pairs:
        os.replace(os.path.join(voice_dir, name + ".tmp"), os.path.join(voice_dir, name))


def keep_backdrops(folder, backdrops, titles=None):
    """Confirm each new backdrop file and drop the rest, after the settings are saved.

    What plain replaces and every file sent but not kept are dropped, so the media step after
    the page uses only what Finish confirmed. A new file's name (R-INS-67) goes with it.
    """
    for key, value in backdrops.items():
        if value == "new":
            process_media.mark_ready(folder, key, (titles or {}).get(key, ""))
        elif value == "plain":
            process_media.drop_slot(folder, key)
    process_media.clear_uploads(folder)


def keep_photo(folder, choice):
    """Keep, replace or remove the assistant's photo after a save (R-INS-68).

    Only the copy in the media folder is ever written or removed; a photo sent but not kept is
    dropped with the other uploads.
    """
    if choice not in PHOTO_CHOICES:
        return
    path = personal_path.settings_path(folder)
    cfg = first_run.load_json(path, {})
    if choice == "new":
        kept = process_media.keep_photo(folder)
        if not kept:
            return
        cfg["assistant_photo"] = kept
    else:
        process_media.remove_photo(folder)
        cfg.pop("assistant_photo", None)
    first_run.write_json(path, cfg)


def saved_photo(folder):
    """Return {"name"} for the assistant's photo kept in the media folder, or None (R-INS-68)."""
    path = personal_path.settings_path(folder)
    try:
        cfg = first_run.load_json(path, {})
    except (OSError, ValueError):
        return None
    entry = cfg.get("assistant_photo") if isinstance(cfg, dict) else None
    file = entry.get("file") if isinstance(entry, dict) else None
    if not (isinstance(file, str) and process_media.PHOTO_FILE.match(file)):
        return None
    if not os.path.isfile(os.path.join(process_media.media_folder(folder), file)):
        return None
    name = plain_text(entry.get("name")) or ""
    return {"name": "" if KEY_LOOKS.match(name) else name[:BACKDROP_NAME_MAX]}


def saved_backdrops(folder):
    """Return the saved backdrops the page shows: {place: {"kind", "name"}} or {"kind": "plain"}.

    A photo or video counts only while its loop is still in the folder Setup puts it in
    (process_media.media_folder); a name shaped like a
    key is shown as "". Places with no entry are left out (they take turns with the old loops).
    A place saved as a day and night pair is {"kind": "pair", "day", "night"}, each {"kind",
    "name"} and only while its loop is in the folder the program plays from; the pair is shown
    over a flat file, as the program plays it.
    """
    path = personal_path.settings_path(folder)
    try:
        cfg = first_run.load_json(path, {})
    except (OSError, ValueError):
        return {}
    raw = cfg.get("backdrops") if isinstance(cfg, dict) else None
    out = {}
    for key, entry in (raw.items() if isinstance(raw, dict) else ()):
        if not backdrop_key_ok(key) or not isinstance(entry, dict):
            continue
        kind, file = entry.get("kind"), entry.get("file")
        lights = {} if kind == "plain" else saved_loops.kept_lights(folder, entry)
        if kind == "plain":
            out[key] = {"kind": "plain"}
        elif lights:
            out[key] = {"kind": "pair", **{side: {
                "kind": light["kind"],
                "name": (plain_text(light["name"]) or "")[:BACKDROP_NAME_MAX]}
                for side, light in lights.items()}}
        elif (kind in ("photo", "video") and isinstance(file, str)
              and process_media.BACKDROP_FILE.match(file)
              and os.path.isfile(os.path.join(process_media.media_folder(folder), file))):
            name = plain_text(entry.get("name")) or ""
            out[key] = {"kind": kind, "name": name[:BACKDROP_NAME_MAX],
                        "title": backdrop_title(entry.get("title"))}
    return out


def section_names(folder):
    """Return {"own:<saved name>": the name the home page shows}, by the program's own rule."""
    try:
        rule = program_import.load(folder, "services.own_links", NAME_FILES)
        cfg = first_run.load_json(personal_path.settings_path(folder), {})
        return {"own:" + saved: name for saved, name in rule.section_names(cfg).items()}
    except Exception:  # boundary: no rule, damaged settings: it costs these names, not the page
        return {}


def saved_voice(folder):
    """Tell whether the recording and its words are saved: {"recording", "words"} as True/False.

    Only whether each file is there and not empty is looked at; neither is ever read, so the
    page can say what is kept without being sent the recording or its words.
    """
    voice_dir = os.path.join(os.path.abspath(folder), VOICE_FOLDER)

    def there(name):
        try:
            return os.path.getsize(os.path.join(voice_dir, name)) > 0
        except OSError:
            return False

    return {"recording": there("sample.wav"), "words": there("sample.txt")}


def saved_icon(folder):
    r"""Return the saved icon picture (R-INS-88): "head", "robot", or "" for none or anything else.

    Kept in data\app_icon.txt, never in config.json, so it stays when the settings are replaced.
    """
    path = os.path.join(os.path.abspath(folder), "data", APP_ICON_FILE)
    try:
        with open(path, encoding="utf-8") as f:
            word = f.read(64).strip()
    except (OSError, ValueError):
        return ""
    return word if word in APP_ICONS else ""


def keep_icon(folder, pick):
    r"""Write a known pick to data\app_icon.txt; anything else leaves the file as it is."""
    if pick not in APP_ICONS:
        return
    path = os.path.join(os.path.abspath(folder), "data", APP_ICON_FILE)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    temp = path + ".tmp"
    with open(temp, "w", encoding="utf-8", newline="") as f:
        f.write(pick)
    os.replace(temp, path)
