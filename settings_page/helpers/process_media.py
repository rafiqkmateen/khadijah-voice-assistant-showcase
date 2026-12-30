r"""Turn the photos and videos picked on the setup page into backdrop loops (plain installer).

Usage: python process_media.py --folder "<app folder>" [--ffmpeg PATH]

Backdrops (--folder, setup 1.0.3): the setup page asks, place by place (Home, each ticked section,
Calendar, Tasks and WhatsApp), for a photo or a video, or plain. The setup server streams a picked
file into <app folder>\backdrops-in (store_upload), where it takes the place of an earlier pick
only once it is whole (R-STP-56), and Finish marks it ready (mark_ready); a file never confirmed
is dropped. This step turns each ready file into that place's own silent loop in home-media,
backdrop-<place>.mp4, records it in data\config.json "backdrops" as {"kind", "name",
"file", "title" when named}, and removes the waiting copy. A place set to plain loses its loop. A
place left as it is keeps its loop and its entry. A file that will not convert leaves its place as
it was; without FFmpeg the ready files wait for the next run.

When the settings name another media folder (media_folder: the program's clips folder, or the
personal settings' own), the loops go there instead. It may be the person's own folder, so
nothing in it is removed or written over: a plain place only stops showing its loop, and a file
already under a new loop's name is renamed to <name>.old-<n>, also one that lands there at the
last instant. When it cannot be reached or a file in it is in use, the pick waits; when it goes
away while FFmpeg runs, the pick counts as a file that will not convert. A loop is made in a
working file of this run's own, <name>.part-<random>.mp4 (claim_part); one that a stopped run left
stays, for nothing proves whose it is. The settings name each loop once it is in place, before its
waiting copy is removed, so a run that stops loses no loop already made.

The shape (setup 1.0.6, the owner's order): a loop keeps its file's own shape. It is never
cropped and never enlarged; a very large file is only made smaller, to fit inside WIDE_MAX
(TOOL_MAX behind a tool screen), with even sizes; a video with non-square pixels keeps the shape
it is shown in. The installed page reads each clip's real size
and fills the screen with one centred cut. Loops an earlier setup made keep the 3840 by 1080
frame they were cut to until their photo or video is picked again.

Setup makes no other loops (the owner's order, 2026-11-27); files in home-media that are not a
backdrop are never touched here.
"""

import argparse
import functools
import hashlib
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import threading

import personal_path  # beside this file
from setup_page import saved_loops

VIDEOS = {".mp4", ".mov", ".mkv", ".webm", ".avi", ".m4v"}
PICTURES = {".jpg", ".jpeg", ".png", ".webp"}
VIDEO_SECONDS = 30
PICTURE_SECONDS = 10
WIDE_MAX = (3840, 2160)  # Home and the sections: the largest a loop is kept (width, height)
TOOL_MAX = (1920, 1920)  # behind Calendar, Tasks and WhatsApp: smaller, upright allowed


def _keep_shape(most, video=False):
    """FFmpeg's filter: the file's own shape, made smaller only to fit `most`, even sizes.

    A video whose pixels are not square (`video`) first has one side made smaller so they are,
    keeping the shape it is shown in (audit 1.0.6, item 8). A photo never: FFmpeg reads a JPEG's
    dots per inch as a pixel shape, but a photo is shown with square pixels.
    """
    w, h = most
    square = "scale=w=iw*min(1\\,sar):h=ih/max(1\\,sar),setsar=1," if video else ""
    return (f"{square}scale=w=min({w}\\,iw):h=min({h}\\,ih):force_original_aspect_ratio=decrease"
            ":force_divisible_by=2,setsar=1,fps=30,format=yuv420p")


FILTER = _keep_shape(WIDE_MAX)
TOOL_FILTER = _keep_shape(TOOL_MAX)
VIDEO_FILTER = _keep_shape(WIDE_MAX, video=True)
TOOL_VIDEO_FILTER = _keep_shape(TOOL_MAX, video=True)

INCOMING = "backdrops-in"  # inside the install folder: picked files waiting for this step
MEDIA_DIR = "home-media"  # inside the install folder (settings.HOME_MEDIA_DIR's default)
# data\config.json may point the media folder elsewhere (util.home_media)
MEDIA_SETTING = "home_media_live_dir"
TOOL_PLACES = ("calendar", "tasks", "whatsapp")  # full-screen pictures behind the tool screens
BACKDROP_FILE = re.compile(r"^backdrop-[a-z0-9-]{1,40}\.mp4$")
_PLAIN_KEY = re.compile(r"^[a-z]{2,20}$")
CHUNK = 1024 * 1024  # bytes written at a time: a large video never sits in memory
GONE = ".gone"  # ends the mark beside a waiting file that was dropped but could not be removed
CLAIM_TRIES = 20  # how often another name is tried when a file has just taken one


def _install_media(folder):
    """Return the install's own home-media: the one folder Setup removes or writes over in."""
    return os.path.join(os.path.abspath(str(folder)), MEDIA_DIR)


def _is_named(folder, media):
    """Tell whether some settings name `media`, so it may be the person's own folder."""
    return (os.path.normcase(os.path.abspath(media))
            != os.path.normcase(_install_media(folder)))


def media_folder(folder):
    """Return the home media folder of the install in `folder`.

    The clips folder the program's own rule names when it reads the settings Setup writes
    (saved_loops.named_clips_folder). Otherwise config.json "home_media_live_dir" of the settings
    this install reads (the owner's, when there is a personal folder) when it is an absolute
    path, else home-media inside the install folder.
    """
    named = saved_loops.named_clips_folder(folder)
    if named:
        return named
    folder = os.path.abspath(str(folder))
    try:
        with open(personal_path.settings_path(folder), encoding="utf-8-sig") as f:
            cfg = json.load(f)
    except (OSError, ValueError):
        cfg = None
    value = cfg.get(MEDIA_SETTING) if isinstance(cfg, dict) else None
    value = value.strip() if isinstance(value, str) else ""
    if value and os.path.isabs(value):
        return os.path.normpath(value)
    return _install_media(folder)


def find_ffmpeg():
    """FFmpeg on the PATH, or in the folder winget links it into; None when it is not installed."""
    found = shutil.which("ffmpeg")
    if found:
        return found
    base = os.environ.get("LOCALAPPDATA")
    if base:
        link = os.path.join(base, "Microsoft", "WinGet", "Links", "ffmpeg.exe")
        if os.path.isfile(link):
            return link
    return None


def ffmpeg_command(ffmpeg, source, out, picture, video_filter=FILTER):
    """Return the FFmpeg command for one file, as a list (never a shell line: spaces are safe)."""
    head = [ffmpeg, "-y", "-hide_banner", "-loglevel", "error"]
    if picture:
        head += ["-loop", "1", "-framerate", "30", "-i", source, "-t", str(PICTURE_SECONDS)]
    else:
        head += ["-i", source, "-t", str(VIDEO_SECONDS)]
    return head + [
        "-an",
        "-vf",
        video_filter,
        "-c:v",
        "libx264",
        "-preset",
        "medium",
        "-crf",
        "23",
        "-movflags",
        "+faststart",
        out,
    ]


# ---- backdrops: one loop per place (setup 1.0.3) -----------------------------------------------

def kind_of(name):
    """Return "photo" or "video" by the file name's ending, or None for anything else."""
    ext = os.path.splitext(str(name or ""))[1].lower()
    return "photo" if ext in PICTURES else "video" if ext in VIDEOS else None


def slot(key):
    """Return the safe file stem for a place: its id, or own-<hash> for an own section."""
    key = str(key)
    if _PLAIN_KEY.match(key):
        return key
    return "own-" + hashlib.sha1(key.casefold().encode("utf-8")).hexdigest()[:10]


def loop_name(key):
    """Return the name of a place's own loop in home-media."""
    return "backdrop-" + slot(key) + ".mp4"


def _incoming(folder):
    return os.path.join(os.path.abspath(folder), INCOMING)


def _move_aside(path):
    """Rename a file to the first free <path>.old-<n>; return that name."""
    num = 0
    for _ in range(CLAIM_TRIES):
        num += 1
        while os.path.lexists(f"{path}.old-{num}"):
            num += 1
        try:
            os.rename(path, f"{path}.old-{num}")
        except FileExistsError:  # taken since it was looked at
            continue
        return f"{path}.old-{num}"
    raise FileExistsError(f"no free name beside {path}")


def _put_beside_the_old(part, target):
    """Move a finished loop to `target` in the person's folder, keeping what was there.

    A file under that name is renamed to <name>.old-<n>, which nothing plays; it is never removed
    or written over, and gets its name back when the new loop cannot take its place. Only os.rename
    is used: on Windows it refuses a name that is taken, so a file that lands there at the last
    instant is kept in the same way. Whatever is refused, the old file is whole, under its own
    name or its .old one.
    """
    aside = None
    try:
        for _ in range(CLAIM_TRIES):
            try:
                os.rename(part, target)
                return
            except FileExistsError:
                aside = _move_aside(target)
        raise FileExistsError(f"{target} is taken again and again")
    except OSError:
        if aside:
            try:
                os.rename(aside, target)
            except OSError:  # in use, or another file has the name now: it stays whole as .old
                pass
        raise


def claim_part(stem, end=""):
    """Make this run's own empty working file, <stem>.part-<random><end>; return its path.

    It is made only where no file has that name, so nobody's file is written over. OSError when
    the folder cannot take it.
    """
    for _ in range(CLAIM_TRIES):
        part = f"{stem}.part-{secrets.token_hex(4)}{end}"
        try:
            with open(part, "xb"):
                return part
        except FileExistsError:
            continue
    raise FileExistsError(f"no free working name beside {stem}")


def drop_part(part):
    """Remove a working file, a sent copy or a plain place's loop; one held open stays."""
    try:
        remove_file(part)
    except OSError:
        pass


def put_in_media(folder, media, part, target):
    """Move a finished file to `target` in the media folder of the install in `folder`.

    A folder some settings name may be the person's own, so what was there is kept beside it.
    """
    if _is_named(folder, media):
        _put_beside_the_old(part, target)
    else:
        os.replace(part, target)


def remove_file(path):
    """Remove a file; one that is not there is no fault."""
    try:
        os.remove(path)
    except FileNotFoundError:
        pass


# ---- a pick that waits (R-STP-56) ---------------------------------------------------------------
# A waiting pick is its file, <place>.part-<random><ending>, and a note, <place>.json, that names
# that file. Only the note says which file counts, so the pick changes in the one moment the note
# is replaced. The owner's Settings (k2_media) and the assistant's photo keep theirs the same way.
_turn = threading.RLock()  # in this program's memory only: nothing of it is left after a crash


def in_turn(step):
    """Let a step on the waiting picks run only while no other one runs."""
    @functools.wraps(step)
    def alone(*args, **kwargs):
        with _turn:
            return step(*args, **kwargs)
    return alone


def _film_names(stem):
    """Return the pattern of the names a place's waiting file has, or had before R-STP-56."""
    photo = stem == PHOTO_STEM
    ends = "|".join(end[1:] for end in sorted(PHOTO_ENDS if photo else VIDEOS | PICTURES))
    stem = re.escape(stem)
    before = stem + r"\.upload" if photo else stem
    return rf"(?:{stem}\.part-[0-9a-f]{{8}}|{before})\.(?:{ends})"


def _is_ours(name, stem, end):
    """Tell whether this program gives, or gave, that name to a file of the place `stem`.

    This alone says what a clean-up may remove, so the whole name must fit: its waiting file, its
    note, the note half written, a mark, and the half-sent file of before.
    """
    film, note, mark = _film_names(stem), re.escape(stem + end), re.escape(GONE)
    return bool(re.fullmatch(rf"{film}(?:{mark})?|{note}(?:\.tmp)?"
                             rf"|{re.escape(stem)}(?:{mark}|\.part)", name))


def _names(base):
    try:
        return sorted(os.listdir(base))
    except OSError:
        return []


def _read_note(path):
    """Return a note's content, or None when it is missing or cannot be read."""
    try:
        with open(path, encoding="utf-8") as f:
            note = json.load(f)
    except (OSError, ValueError):
        return None
    return note if isinstance(note, dict) else None


def _film(base, stem, note):
    """Return the path of the file a note names, or None; never one outside the place's own names.

    A note from before R-STP-56 names none: its file has the place's name.
    """
    if note is None:
        return None
    name = note.get("file")
    if "file" not in note:
        name = stem + str(note.get("ext"))
        if stem == PHOTO_STEM:
            name = next((n for n in _names(base) if _WAITING_PHOTO.match(n)), None)
    if not isinstance(name, str) or not re.fullmatch(_film_names(stem), name):
        return None
    return os.path.join(base, name)


def _is_dropped(base, stem, note, film):
    """Tell whether a mark says the pick counts as gone; one without a file name is older."""
    return (os.path.lexists(film + GONE)
            or ("file" not in note and os.path.lexists(os.path.join(base, stem + GONE))))


@in_turn
def read_pick(base, stem, end=".json"):
    """Return the note of the pick that waits for a place (with "data": its file), or None."""
    note = _read_note(os.path.join(base, stem + end))
    film = _film(base, stem, note)
    if not film or not os.path.isfile(film) or _is_dropped(base, stem, note, film):
        return None
    return dict(note, data=film)


def put_pick(base, stem, ext, note, chunks, end=".json", check=None):
    """Write a picked file, chunk by chunk, and make it the pick that waits for its place.

    The earlier pick waits as it was until the new file is whole, `check` has passed it and the
    note names it. Whatever fails before that is raised, and only the new file is removed.
    """
    os.makedirs(base, exist_ok=True)
    part, named = claim_part(os.path.join(base, stem), ext), False
    try:
        with open(part, "wb") as out:
            for chunk in chunks:
                out.write(chunk)
            out.flush()
            if check:
                check(part)
            with _turn:  # the file is still open, so no clean-up can remove it before it is named
                _write_json(os.path.join(base, stem + end),
                            dict(note, file=os.path.basename(part)))
                named = True
    finally:
        if not named:
            drop_part(part)
    clear_left_overs(base, stem, end)


@in_turn
def drop_pick(base, stem, end=".json"):
    """Remove the pick that waits for a place, its note first; return the first refusal or None.

    With the note gone nothing names the file any more. When both are held open elsewhere, a GONE
    mark beside the file says the pick is gone, when that can be written.
    """
    note = os.path.join(base, stem + end)
    film, refused = _film(base, stem, _read_note(note)), None
    for path in (note, film) if film else (note,):
        try:
            remove_file(path)
        except OSError as exc:
            refused = refused or exc
    if not film:  # nobody knows which file the note names, so none of the place's may stay
        for name in _names(base):
            if re.fullmatch(_film_names(stem), name):
                drop_part(os.path.join(base, name))
    elif os.path.lexists(note) and os.path.lexists(film):
        try:
            with open(film + GONE, "wb"):
                pass
        except OSError:  # the refusal itself is returned
            pass
    return refused


@in_turn
def clear_left_overs(base, stem, end=".json"):
    """Remove quietly what earlier picks of a place left; the pick that waits stays.

    What is held open, a file still arriving too, stays for the next time.
    """
    path = os.path.join(base, stem + end)
    note = _read_note(path)
    if note is None and os.path.lexists(path):
        return  # not readable now, so nobody knows which file it names
    film, keep = _film(base, stem, note), ()
    if film and _is_dropped(base, stem, note, film):
        drop_pick(base, stem, end)
    if film and os.path.lexists(film) and os.path.lexists(path):
        name = os.path.basename(film)
        keep = (stem + end, name, name + GONE, stem + GONE)
    for name in _names(base):
        if name not in keep and _is_ours(name, stem, end):
            drop_part(os.path.join(base, name))


def _is_place(stem):
    """Tell whether a file stem is slot()'s for a place a backdrop can go behind."""
    if re.fullmatch(r"own-[0-9a-f]{10}", stem):
        return True
    try:
        from setup_page import choices  # imported here, as the page imports this file
    except ImportError:
        return False
    return choices.backdrop_key_ok(stem)


def drop_slot(folder, key):
    """Remove whatever waits for a place.

    The fault is raised when another program holds the pick open. It counts as gone all the same
    (drop_pick), so no later run makes it against the person's choice.
    """
    base, stem = _incoming(folder), slot(key)
    refused = drop_pick(base, stem)
    clear_left_overs(base, stem)
    if refused:
        raise refused


@in_turn
def _clear_slot(folder, key, remove):
    """Remove a place's pick by `remove`: remove_file raises a refusal, drop_part does not.

    The note goes after its file, so that a refused pick still waits whole.
    """
    base, stem = _incoming(folder), slot(key)
    pick = read_pick(base, stem)
    if pick:
        remove(pick["data"])
    remove(os.path.join(base, stem + ".json"))
    clear_left_overs(base, stem)


def store_upload(folder, key, name, chunks):
    """Write a picked file for a place, chunk by chunk, and note it as sent but not confirmed.

    `chunks` is any iterable of bytes (the setup server reads its socket in CHUNK pieces). It
    takes the place of an earlier pick in one step, once it is whole (put_pick); on any fault the
    earlier one waits as it was and the fault is raised.
    """
    kind = kind_of(name)
    if kind is None:
        raise ValueError("not a photo or a video")
    ext = os.path.splitext(name)[1].lower()
    note = {"key": key, "name": name, "kind": kind, "ext": ext, "state": "upload"}
    put_pick(_incoming(folder), slot(key), ext, note, chunks)
    return note


@in_turn
def waiting(folder, state=None):
    """Return the notes of the files waiting in backdrops-in (with "data": the file's path).

    Only notes whose file is there and that drop_slot did not mark as gone; `state` "upload"
    (sent, not confirmed) or "ready" (confirmed at Finish) picks one kind. Sorted by place.
    """
    base, out = _incoming(folder), []
    for name in _names(base):
        note = read_pick(base, name[:-5]) if name.endswith(".json") else None
        if not note or not isinstance(note.get("key"), str) or slot(note["key"]) != name[:-5]:
            continue
        if state is None or note.get("state") == state:
            out.append(note)
    return sorted(out, key=lambda n: n["key"])


TITLE_MAX = 60  # letters of a backdrop's own name (setup 1.0.6, R-INS-67)


@in_turn
def mark_ready(folder, key, title=""):
    """Confirm a sent file for a place (Finish); False when nothing was sent for it.

    `title`: the backdrop's own name the person kept on the page, recorded with its loop.
    """
    for note in waiting(folder, "upload"):
        if note["key"] == key:
            note = {k: v for k, v in note.items() if k != "data"}
            note["state"] = "ready"
            note["title"] = " ".join(str(title or "").split())[:TITLE_MAX]
            _write_json(os.path.join(_incoming(folder), slot(key) + ".json"), note)
            return True
    return False


@in_turn
def clear_uploads(folder):
    """Drop every file sent but never confirmed (the photo's too), and what earlier picks left.

    One that another program holds open stays and is no fault: nothing uses it unless the person
    confirms it at a later Finish.
    """
    for note in waiting(folder, "upload"):
        _clear_slot(folder, note["key"], drop_part)
    _drop_waiting_photo(folder)
    base = _incoming(folder)
    stems = {name.split(".")[0] for name in _names(base)
             if _is_ours(name, name.split(".")[0], ".json")}
    for stem in stems:
        if _is_place(stem):
            clear_left_overs(base, stem)


# ---- the assistant's photo (setup 1.0.6, R-INS-68) ----------------------------------------------
# One optional photo for the face circle. The page sends its bytes (store_photo, into backdrops-in
# under a name of its own, never a path from the request); Finish keeps a copy in the media folder
# as assistant-photo.<ext> (keep_photo), replacing an earlier copy; remove_photo takes the copy
# away. The person's own file is never changed or deleted, and no FFmpeg is needed. In a named
# clips folder nothing is removed, and a file already under the name is kept beside the new one.
PHOTO_ENDS = (".jpg", ".jpeg", ".png", ".webp")
PHOTO_STEM = "assistant-photo"
PHOTO_NOTE = ".name"  # ends the note of the photo that waits
# services/place_media.py holds the same rule for the running app; a test keeps them equal
PHOTO_FILE = re.compile(r"^assistant-photo\.(jpg|jpeg|png|webp)$")
# a photo that waited before its note named its file
_WAITING_PHOTO = re.compile(r"^assistant-photo\.upload(\.jpg|\.jpeg|\.png|\.webp)$")


def photo_end(name):
    """Return a photo file name's ending (.jpg, .jpeg, .png or .webp), or None."""
    ext = os.path.splitext(str(name or ""))[1].lower()
    return ext if ext in PHOTO_ENDS else None


def photo_bytes_ok(head, ext):
    """Tell whether a file's first bytes are the picture its ending says (JPEG, PNG or WebP)."""
    if ext in (".jpg", ".jpeg"):
        return head[:3] == b"\xff\xd8\xff"
    if ext == ".png":
        return head[:8] == b"\x89PNG\r\n\x1a\n"
    if ext == ".webp":
        return head[:4] == b"RIFF" and head[8:12] == b"WEBP"
    return False


@in_turn
def _drop_waiting_photo(folder):
    """Remove the sent photo quietly, then its name; a photo that stays keeps its name."""
    base = _incoming(folder)
    pick = read_pick(base, PHOTO_STEM, PHOTO_NOTE)
    if pick:
        drop_part(pick["data"])
    clear_left_overs(base, PHOTO_STEM, PHOTO_NOTE)


def store_photo(folder, name, chunks):
    """Write the sent photo, chunk by chunk, to wait for Finish; return its ending.

    Raises ValueError for another kind of file (by its ending or its first bytes). On any fault
    an earlier photo waits as it was (put_pick).
    """
    ext = photo_end(name)
    if ext is None:
        raise ValueError("not a jpg, png or webp photo")

    def is_picture(part):
        with open(part, "rb") as f:
            if not photo_bytes_ok(f.read(16), ext):
                raise ValueError("the file is not the picture its name says")

    put_pick(_incoming(folder), PHOTO_STEM, ext, {"name": str(name)[:120]}, chunks,
             end=PHOTO_NOTE, check=is_picture)
    return ext


def photo_waiting(folder):
    """Return the path of the photo sent to the page and not yet kept, or None."""
    pick = read_pick(_incoming(folder), PHOTO_STEM, PHOTO_NOTE)
    return pick["data"] if pick else None


def remove_photo(folder):
    """Take away the kept copy of the assistant's photo, from the program's own folder only."""
    media = _install_media(folder)
    try:
        names = os.listdir(media)
    except OSError:
        return
    for name in names:
        if PHOTO_FILE.match(name):
            remove_file(os.path.join(media, name))


def keep_photo(folder):
    """Keep the photo sent to the page as the media folder's copy; return {"file", "name"}.

    None when no photo waits. An earlier copy is replaced; in a named clips folder it is kept
    beside the new one. OSError when the folder cannot take it: a named folder then has what was
    there, but in the program's own folder the earlier copy may be gone already. A sent copy that
    another program holds open stays for a later clean-up and is no fault.
    """
    pick = read_pick(_incoming(folder), PHOTO_STEM, PHOTO_NOTE)
    if not pick:
        return None
    sent = pick["data"]
    ext = os.path.splitext(sent)[1]
    name = pick.get("name")
    name = name if name and isinstance(name, str) else PHOTO_STEM + ext
    media = media_folder(folder)
    os.makedirs(media, exist_ok=True)
    target = os.path.join(media, PHOTO_STEM + ext)
    if _is_named(folder, media):  # it may be on another drive
        part = claim_part(target)
        try:
            shutil.copyfile(sent, part)
            _put_beside_the_old(part, target)
        except OSError:
            drop_part(part)
            raise
        drop_part(sent)
    else:
        remove_photo(folder)
        os.replace(sent, target)
    drop_part(os.path.join(_incoming(folder), PHOTO_STEM + PHOTO_NOTE))
    return {"file": PHOTO_STEM + ext, "name": name}


def _write_json(path, data):
    part = path + ".tmp"
    with open(part, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(part, path)


def _place_words(key):
    return key[4:] if key.startswith("own:") else key.capitalize()


def run_backdrops(folder, ffmpeg="", runner=subprocess.run, print_fn=print):
    """Make each confirmed backdrop into its place's loop; return 0 (nothing stops Setup).

    `ffmpeg` "" means look for it; None means it is known to be missing.
    """
    folder = os.path.abspath(folder)
    config_path = personal_path.settings_path(folder)
    clear_uploads(folder)
    try:
        with open(config_path, encoding="utf-8-sig") as f:
            cfg = json.load(f)
    except FileNotFoundError:
        cfg = {}
    except (OSError, ValueError):
        print_fn("The saved settings could not be read, so the backdrops were left as they were.")
        return 0
    if not isinstance(cfg, dict):
        return 0
    saved = cfg.get("backdrops") if isinstance(cfg.get("backdrops"), dict) else {}
    media = media_folder(folder)
    named = _is_named(folder, media)
    for key, entry in saved.items():  # plain: the place's own loop goes, never from a named folder
        if (not named and isinstance(key, str) and isinstance(entry, dict)
                and entry.get("kind") == "plain"):
            drop_part(os.path.join(media, loop_name(key)))  # one in use goes at a later run
    ready = waiting(folder, "ready")
    if not ready:
        return 0
    if ffmpeg == "":
        ffmpeg = find_ffmpeg()
    if not ffmpeg:
        print_fn(
            f"FFmpeg is not installed, so the photos and videos you picked wait in "
            f"{_incoming(folder)}. Install it "
            "(winget install --source winget Gyan.FFmpeg), then run Setup again."
        )
        return 0
    try:
        os.makedirs(media, exist_ok=True)
    except OSError:
        print_fn(
            f"The clips folder {media} cannot be reached, so the photos and videos you picked "
            f"wait in {_incoming(folder)}. Run Setup again when it is there."
        )
        return 0
    made = {}
    for note in ready:
        key, final = note["key"], loop_name(note["key"])
        try:
            part = claim_part(os.path.join(media, final[:-4]), ".mp4")
        except OSError:
            print_fn(f"No new file could be made in the clips folder, so {note['name']} waits for "
                     "the next run of Setup.")
            continue
        tool, photo = key in TOOL_PLACES, note["kind"] == "photo"
        video_filter = ((TOOL_FILTER if photo else TOOL_VIDEO_FILTER) if tool
                        else (FILTER if photo else VIDEO_FILTER))
        try:
            done = runner(
                ffmpeg_command(ffmpeg, note["data"], part, photo, video_filter),
                capture_output=True,
                text=True,
                timeout=900,
            )
            ok = done.returncode == 0 and os.path.getsize(part) > 0
        except (OSError, subprocess.SubprocessError):
            ok = False
        if ok:
            target = os.path.join(media, final)
            try:
                put_in_media(folder, media, part, target)
            except OSError:
                drop_part(part)
                print_fn(f"{final} is in use, so {note['name']} waits for the next run of Setup.")
                continue
            made[key] = {"kind": note["kind"], "name": note["name"], "file": final}
            if isinstance(note.get("title"), str) and note["title"].strip():
                made[key]["title"] = note["title"].strip()[:TITLE_MAX]
            cfg["backdrops"] = dict(saved, **made)
            _write_json(config_path, cfg)  # now, so a stop later on leaves no loop without a name
        else:
            drop_part(part)
            print_fn(
                f"{note['name']} could not be turned into a backdrop, so "
                f"{_place_words(key)} keeps what it had."
            )
        # a loop in place is named by now, so its sent copy may stay; else a refusal is raised
        _clear_slot(folder, key, drop_part if ok else remove_file)
    if made:
        count = len(made)
        print_fn(f"Backdrops: {count} made ({', '.join(_place_words(k) for k in made)}).")
    return 0


def main(argv=None):
    """Command-line entry point."""
    ap = argparse.ArgumentParser(
        description="Turn the photos and videos picked in Setup into backdrop loops."
    )
    ap.add_argument("--folder", required=True,
                    help="the install folder: make the backdrops picked in Setup")
    ap.add_argument("--ffmpeg", default="", help="FFmpeg's path (default: look for it)")
    args = ap.parse_args(argv)
    run_backdrops(args.folder, ffmpeg=args.ffmpeg or "")
    return 0


if __name__ == "__main__":
    sys.exit(main())
