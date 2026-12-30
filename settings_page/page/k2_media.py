r"""Khadijah 2's backdrop files: a picked file kept until Finish, then made into a loop (CL-368).

A photo or video picked on the page for one place and light is streamed into
<Khadijah 2>\backdrops-in\k2\<place>-<light>.part-<random><ext>, and a small note,
<place>-<light>.json, names it (store_upload); nothing else is ever written there. A newer pick
takes the place of an earlier one only once it is whole (R-STP-56). At Finish a picked file becomes
a silent loop in Khadijah 2's own home-media under a new name of its own,
backdrop-<place>-<light>[-n].mp4, with the public
media step's own FFmpeg command and filters (process_media). It is written under a working name of
its own that is claimed first (<name>.part-<random>.mp4), then given a free name when whole, never
in place of a file, so no other slot, no loop already made and no file of a person changes
(R-PRV-37, R-STP-56). The working file of a run that was stopped stays, for nothing proves whose
it is. FFmpeg is looked up, never installed (R-PRV-48 e); with a runner given (tests) it is not
looked up. In setup mode the final clips of the master folder are copied into home-media as they
are, never made again (R-PRV-40); a media folder some settings name keeps a different file already
under a clip's name, beside the new one.
"""

import filecmp
import os
import shutil
import subprocess

import process_media  # noqa: E402  (the public media step's names, command and file steps)

from . import k2_page

INCOMING = os.path.join(process_media.INCOMING, "k2")  # inside Khadijah 2's folder
NAME_MAX = 120  # letters of a picked file's name kept beside it


def _incoming(folder):
    return os.path.join(os.path.abspath(str(folder)), INCOMING)


def _stem(place, light):
    if place not in k2_page.PLACE_IDS or light not in k2_page.LIGHTS:
        raise ValueError("not a place and light on this page")
    return f"{place}-{light}"


def store_upload(folder, place, light, name, chunks):
    """Write one picked file for a place and light, chunk by chunk; return its note.

    It takes the place of an earlier pick in one step, once it is whole; on any fault the earlier
    one waits as it was and the fault is raised (process_media.put_pick).
    """
    kind = process_media.kind_of(name)
    if kind is None:
        raise ValueError("not a photo or a video")
    ext = os.path.splitext(name)[1].lower()
    note = {"place": place, "light": light, "name": str(name)[:NAME_MAX], "kind": kind,
            "ext": ext}
    process_media.put_pick(_incoming(folder), _stem(place, light), ext, note, chunks)
    return note


@process_media.in_turn
def waiting(folder):
    """Return {(place, light): note with "data", the file's path} of the files waiting."""
    base, out = _incoming(folder), {}
    for place in k2_page.PLACE_IDS:
        for light in k2_page.LIGHTS:
            note = process_media.read_pick(base, _stem(place, light))
            if note:
                out[(place, light)] = note
    return out


@process_media.in_turn
def drop(folder, place, light, made=None):
    """Remove the pick that waits for one place and light; no fault is raised.

    `made`: the picked file a loop was made of. When a newer pick waits by now, only that file
    goes. A pick that cannot be removed counts as gone (process_media.drop_pick).
    """
    base, stem = _incoming(folder), _stem(place, light)
    pick = process_media.read_pick(base, stem)
    if made and (pick is None or pick["data"] != made):
        process_media.drop_part(made)
    else:
        process_media.drop_pick(base, stem)


def clear_left_overs(folder):
    """Remove quietly what earlier picks left, for every place and light; no fault is raised."""
    for place in k2_page.PLACE_IDS:
        for light in k2_page.LIGHTS:
            process_media.clear_left_overs(_incoming(folder), _stem(place, light))


def _filter(place, photo):
    if place in k2_page.TOOL_PLACES:
        return process_media.TOOL_FILTER if photo else process_media.TOOL_VIDEO_FILTER
    return process_media.FILTER if photo else process_media.VIDEO_FILTER


def new_name(media, place, light, taken):
    """Return a loop name for one slot that is not in `taken` and not in home-media yet."""
    base = f"backdrop-{place}-{light}"
    name, n = f"{base}.mp4", 2
    while name in taken or os.path.lexists(os.path.join(media, name)):  # a broken link too
        name, n = f"{base}-{n}.mp4", n + 1
    return name


def find_ffmpeg(runner):
    """Return FFmpeg's path ("ffmpeg" with a runner given); None when it is not installed."""
    if runner is not None:
        return "ffmpeg"
    return process_media.find_ffmpeg()


def make_loop(folder, note, taken, ffmpeg, runner=None):
    """Make one waiting file into a loop in home-media; return its entry, or None on failure.

    The entry names the file really written. Whatever Windows refuses gives None, so the rest of
    the Save goes on, and only the working file this run made is removed.
    """
    media = process_media.media_folder(folder)
    place, light = note["place"], note["light"]
    photo = note.get("kind") == "photo"
    part = None  # this run's own working file, while it has that name
    try:
        os.makedirs(media, exist_ok=True)
        part = process_media.claim_part(os.path.join(media, f"backdrop-{place}-{light}"), ".mp4")
        command = process_media.ffmpeg_command(ffmpeg, note["data"], part, photo,
                                               _filter(place, photo))
        done = (runner or subprocess.run)(command, capture_output=True, text=True, timeout=900)
        if done.returncode != 0 or os.path.getsize(part) == 0:
            return None
        final = _take_new_name(part, media, place, light, taken)
        part = None
    except (OSError, subprocess.SubprocessError):
        return None
    finally:
        if part:
            process_media.drop_part(part)
    return {"kind": "photo" if photo else "video", "name": note.get("name", ""), "file": final}


def _take_new_name(part, media, place, light, taken):
    """Rename a finished loop to a free name for its slot; return that name.

    os.rename refuses a name that is taken (on Windows), so a file that took it since it was
    looked at stays as it is and the next name is tried.
    """
    taken = set(taken)
    for _ in range(process_media.CLAIM_TRIES):
        name = new_name(media, place, light, taken)
        try:
            os.rename(part, os.path.join(media, name))
        except FileExistsError:
            taken.add(name)
            continue
        return name
    raise FileExistsError(f"no free name for {place} {light}")


def copy_final_clips(folder, clips_dir, notes, skip=()):
    """Copy every final clip of the master folder into home-media as it is (setup mode).

    A clip already there with the same bytes is left as it is. A name in `skip` (a loop just
    made from the owner's pick) is not copied over. Returns the names now there.
    """
    media = process_media.media_folder(folder)
    there = []
    for name in k2_page.final_clips(clips_dir):
        if name in skip:
            continue
        source, dest = os.path.join(clips_dir, name), os.path.join(media, name)
        part = None  # this run's own working file, the only one it may remove
        try:
            os.makedirs(media, exist_ok=True)
            if not (os.path.isfile(dest) and filecmp.cmp(source, dest, shallow=False)):
                part = process_media.claim_part(dest)
                shutil.copyfile(source, part)
                process_media.put_in_media(folder, media, part, dest)
            there.append(name)
        except OSError as exc:
            if part:
                process_media.drop_part(part)
            notes.append(f"The final clip {name} could not be copied ({type(exc).__name__}).")
    if there:
        her = k2_page.saved_name(folder)  # her saved name; plain words when none
        where = f"{her}'s media folder" if her else "the media folder"
        notes.append(f"{len(there)} clip(s) and picture(s) are in {where}.")
    return there
