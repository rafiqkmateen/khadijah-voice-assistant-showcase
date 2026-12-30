"""Mission Planner: drone missions (a name, a date, a rough map point), the remembered import folder, and the
import itself — preview, then confirm (Guide: see routes/missions.py for the route contract).

Everything is kept in one small JSON state file (settings.MISSIONS_STATE_FILE), written atomically with
util.jsonfile. An import never deletes or loses a file: preview never moves anything; confirm MOVES a matched file
into Missions/<date>/<mission name>/Photos|Video/ (made as needed). How one file is moved, without
ever overwriting a name or deleting a film that was not copied, stands at the top of
services/mission_copy.py. The answer's `warning` names the files whose original was left alone, and
the copies that a cut-off import left under a temporary name and that may be the only ones.

A state file that is there but cannot be read (damaged, or held by another program) is never taken
for an empty one and never written over: every call answers with the reason, and nothing moves.

A press that saves (create_mission, set_import_folder, set_path, set_flights) waits at most
SAVE_WAIT_SECONDS for an import or another save. Then it is refused, and never carried out later.

An import can be cut off at any moment (Stop ends the program at once). So the list is saved once
before the first file and again after every file, and the import stops when it cannot be saved.
Both preview and confirm first add to the list any footage that already stands in the mission's own
folders and is in no list (_list_again); they never touch those files.
Planned flights (services/flight_plan.py) are kept with set_flights() and written as files with export_flights(), only
inside the mission's own folder (CL-037). Sending footage to Resolve is the Resolve node's job (CL-038).

Matching a file to a mission (preview): a file with a GPS tag counts only if it also falls within
MISSIONS_GPS_MAX_KM of the mission's point (and, when both have a date, within MISSIONS_DATE_WINDOW_DAYS_GPS days
of it); a file with NO GPS tag (most drone video, every photo the camera did not geotag) falls back to matching
the mission's date exactly, using its EXIF capture date for a photo or its file modified date for a video (Pillow
reads EXIF; nothing here reads video metadata, so a video's own date is the best guess available without a new
dependency)."""

import asyncio
import functools
import json
import logging
import os
import re
import stat
import threading
import time
from contextlib import contextmanager
from datetime import date as calendar_date
from datetime import datetime

import features
import settings
from services import drone_model
from services import flight_kmz
from services import flight_plan
from services import mission_copy
from services.mission_media import read_exif_gps_time, video_taken_at
from util.fsutil import open_for_delete
from util.geo import km_apart
from util.jsonfile import read_json, write_json  # noqa: F401  # read_json: for a test
from util.logutil import warn_once

log = logging.getLogger(__name__)

_lock = threading.Lock()  # guards every read-modify-write of the state file
_imports = set()  # the imports that run now, for finish_imports()
LIST_TRIES = 7  # with LIST_PAUSE_SECONDS, 0.6 seconds of waiting for a refused state file
LIST_PAUSE_SECONDS = 0.1
_pause = time.sleep  # tests replace this
SAVE_WAIT_SECONDS = 5  # how long a press waits for an import; the page itself waits 15

_WINDOWS_BAD = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


# --- small helpers -----------------------------------------------------------------------------------------------
def _now_iso():
    return datetime.now().isoformat(timespec="seconds")


def _today_str():
    return datetime.now().strftime("%Y-%m-%d")


def _safe_name(name):
    """A mission name made safe as one Windows folder name: no path separators or reserved characters, trimmed."""
    name = _WINDOWS_BAD.sub(" ", str(name or "")).strip().rstrip(". ")
    name = re.sub(r"\s+", " ", name)
    return name[:80] or "Mission"


def _within_days(date1_str, date2_str, days):
    try:
        d1 = datetime.strptime(date1_str, "%Y-%m-%d")
        d2 = datetime.strptime(date2_str, "%Y-%m-%d")
    except ValueError:
        return True  # an unreadable date is not grounds to reject a GPS match
    return abs((d1 - d2).days) <= days


# --- state file ---------------------------------------------------------------------------------------------------
class _ListUnreadable(Exception):
    """The state file is there but cannot be used. Its text is the reason, as the page shows it.

    `reason` is that text without its last sentence, for a call that only reads the list.
    """

    def __init__(self, damaged):
        path = settings.MISSIONS_STATE_FILE
        held = "or the disk did not answer. Try again in a moment."
        what = f"another program may be using {path}, {held}"
        if damaged:
            advice = "Try again, or copy the backup over it. Do not delete it first"
            what = f"{path} is damaged. {advice}: without that file a new, empty list is started."
        self.reason = f"The missions list could not be read: {what}"
        super().__init__(f"{self.reason} Nothing was changed.")


class _ListBusy(Exception):
    """The list was not free in time for a save. Its text is the answer, as the page shows it."""


@contextmanager
def _lock_to_save(until):
    """Hold the lock for one save; _ListBusy when it is not free before `until` (time.monotonic).

    None is SAVE_WAIT_SECONDS from now. When the time is past, even a free lock is not touched.
    """
    left = SAVE_WAIT_SECONDS if until is None else until - time.monotonic()
    if left <= 0 or not _lock.acquire(timeout=left):
        raise _ListBusy(
            "Nothing was saved, because an import or another save is running. "
            "Try again when it is done."
        )
    try:
        yield
    finally:
        _lock.release()


def _says_when_unreadable(*lists):
    """Let a call answer {"ok": False, "error": reason} when the list is unreadable or busy.

    `lists` are the answer's keys that the page expects as a list; they are then empty.
    """

    def wrap(call):
        @functools.wraps(call)
        def answer(*args, **kwargs):
            try:
                return call(*args, **kwargs)
            except (_ListUnreadable, _ListBusy) as e:
                return {"ok": False, **{key: [] for key in lists}, "error": str(e)}

        return answer

    return wrap


def _state_text():
    """The words of the state file; None only when there is no such file, twice in a row.

    While another file takes its place, Windows can refuse it or say for an instant that it is
    not there. So either answer is asked for again after a pause.
    """
    missing = 0
    for attempt in range(LIST_TRIES):
        try:
            with open(settings.MISSIONS_STATE_FILE, encoding="utf-8") as f:
                return f.read()
        except OSError as e:
            missing = missing + 1 if isinstance(e, FileNotFoundError) else 0
            if missing == 2:
                return None
            if attempt == LIST_TRIES - 1:
                raise
            _pause(LIST_PAUSE_SECONDS)


def _load_state():
    """The saved state, or a new one when there is no file; _ListUnreadable for an unusable one."""
    try:
        text = _state_text()
        data = {} if text is None else json.loads(text)
        if not isinstance(data, dict) or not isinstance(data.setdefault("missions", []), list):
            raise ValueError("it holds no list of missions")
    except (OSError, ValueError, RecursionError) as e:  # refused, not text or JSON, too deep
        warn_once(log, "missions state read", e)
        raise _ListUnreadable(damaged=not isinstance(e, OSError)) from e
    data.setdefault("import_folder", "")
    return data


def _save_state(state):
    """True when the state file was written; callers say so to the page instead of answering ok over a lost save."""
    try:
        write_json(settings.MISSIONS_STATE_FILE, state)
    except OSError as e:
        warn_once(log, "missions state write", e)
        return False
    return True


def _find_mission(state, mission_id):
    return next((m for m in state["missions"] if isinstance(m, dict) and m.get("id") == mission_id), None)


def _media_of(mission):
    """The mission's list of footage; an empty one when the saved value is damaged (not a list)."""
    media = mission.get("media") if isinstance(mission, dict) else None
    return media if isinstance(media, list) else []


# --- scanning and matching -------------------------------------------------------------------------------------
def _media_kind(name):
    """Say "photo" or "video" by the file's ending; None for anything else and for a hidden name (a leading dot)."""
    ext = os.path.splitext(name)[1].lower()
    if name.startswith("."):
        return None
    if ext in settings.MISSIONS_PHOTO_EXTENSIONS:
        return "photo"
    return "video" if ext in settings.MISSIONS_VIDEO_EXTENSIONS else None


def iter_media_files(folder):
    """(path, kind) for every photo/video file under `folder`, its subfolders included (a drone card's DCIM
    layout), up to MISSIONS_MAX_SCAN_FILES. Hidden files and folders are skipped, and so is the Missions folder:
    footage already filed in a mission is never listed, so another import can never move it out."""
    root = os.path.normcase(os.path.realpath(settings.MISSIONS_ROOT))

    def filed(path):
        here = os.path.normcase(os.path.realpath(path))
        return here == root or here.startswith(root.rstrip(os.sep) + os.sep)

    if filed(folder):
        return
    count = 0
    for dirpath, dirnames, filenames in os.walk(folder):
        dirnames[:] = [
            d for d in dirnames if not d.startswith(".") and not filed(os.path.join(dirpath, d))
        ]
        for name in sorted(filenames, key=str.casefold):
            kind = _media_kind(name)
            if not kind:
                continue
            count += 1
            if count > settings.MISSIONS_MAX_SCAN_FILES:
                return
            yield os.path.join(dirpath, name), kind


def _match(lat, lon, file_date, mission):
    """(ok, matched_by, distance_km). matched_by is "gps" or "date" even when ok is False, so the preview can
    say why a file did not match."""
    has_mission_point = mission.get("lat") is not None and mission.get("lon") is not None
    if lat is not None and lon is not None and has_mission_point:
        dist_km = km_apart((lat, lon), (mission["lat"], mission["lon"]))
        date_ok = True
        if file_date and mission.get("date"):
            date_ok = _within_days(
                file_date, mission["date"], settings.MISSIONS_DATE_WINDOW_DAYS_GPS
            )
        return (dist_km <= settings.MISSIONS_GPS_MAX_KM and date_ok), "gps", dist_km
    if file_date and mission.get("date"):
        return file_date == mission["date"], "date", None
    return False, "none", None


def _real_date(text):
    """True when `text` is YYYY-MM-DD and a real day (2026-02-30 is not), so it is safe as a folder name."""
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
        return False
    try:
        calendar_date.fromisoformat(text)
    except ValueError:
        return False
    return True


_PLAIN_NUMBER = re.compile(r"\s*[+-]?(\d+(\.\d*)?|\.\d+)([eE][+-]?\d+)?\s*")


def _map_point(lat, lon):
    """(lat, lon) as floats, or None unless both are finite numbers in range (the flight planner's own check).

    Text such as "10.4" is read as a number; a flag, "nan", "inf" or a number too large for a float is refused, so
    a bad point is never saved."""
    values = []
    for value in (lat, lon):
        if isinstance(value, bool):
            return None
        if isinstance(value, str) and not _PLAIN_NUMBER.fullmatch(value):
            return None  # Python reads "1_0" as 10; only a plain written number counts
        try:
            values.append(float(value))
        except (TypeError, ValueError, OverflowError):
            return None
    if not flight_plan.is_position({"lat": values[0], "lon": values[1]}):
        return None
    return values[0], values[1]


# --- missions --------------------------------------------------------------------------------------------------
def _free_id(state):
    """An id no mission has: the clock in milliseconds, or the next free number. Under the lock."""
    number = int(time.time() * 1000)
    while _find_mission(state, f"m{number}"):
        number += 1
    return f"m{number}"


@_says_when_unreadable()
def create_mission(name, date, lat, lon, until=None):
    name = str(name or "").strip()[: settings.MISSIONS_NAME_MAX]
    if not name:
        return {"ok": False, "error": "Give the mission a name."}
    date = str(date or "").strip() or _today_str()
    if not _real_date(date):
        return {"ok": False, "error": "The date must be a real day, written YYYY-MM-DD."}
    blank = [v is None or str(v).strip() == "" for v in (lat, lon)]
    if all(blank):
        lat_f = lon_f = None
    else:
        point = _map_point(lat, lon)
        if point is None:
            return {
                "ok": False,
                "error": "The map location needs a latitude from -90 to 90 and a longitude from -180 to 180.",
            }
        lat_f, lon_f = point
    mission = {
        "id": "",  # given under the lock, below
        "name": name,
        "date": date,
        "lat": lat_f,
        "lon": lon_f,
        "created_at": _now_iso(),
        "folder": "",
        "media": [],
        "path": [],  # optional flight path: an ordered list of {"lat", "lon"} waypoints, set_path() below
        "flights": [],  # planned flights (services/flight_plan.py), kept by set_flights() below
    }
    with _lock_to_save(until):
        state = _load_state()
        mission["id"] = _free_id(state)
        state["missions"].append(mission)
        saved = _save_state(state)
    if not saved:
        return {
            "ok": False,
            "error": "Could not save the mission. Check that the data folder can be written.",
        }
    return {"ok": True, "mission": mission}


def _good_points(points):
    """The {lat, lon} points of a saved path that are real map points; any other entry is left out."""
    if not isinstance(points, list):
        return []
    good = []
    for p in points:
        point = _map_point(p.get("lat"), p.get("lon")) if isinstance(p, dict) else None
        if point:
            good.append({"lat": point[0], "lon": point[1]})
    return good


def list_missions():
    try:
        state = _load_state()
    except _ListUnreadable as e:
        # The page also asks after an import or a save, so this answer says nothing of changes.
        return {"ok": False, "error": e.reason}
    out = []
    for m in state["missions"]:
        if not isinstance(m, dict):
            continue  # a damaged entry
        m.setdefault(
            "path", []
        )  # missions created before the flight-path feature have no "path" key yet
        # Older code could save "nan", "inf" or 999 as a map point. Such a point cannot be shown or
        # flown, and it would break the reply, so the list leaves it out and the path can be saved again.
        point = _map_point(m.get("lat"), m.get("lon"))
        m["lat"], m["lon"] = point if point else (None, None)
        m["path"] = _good_points(m["path"])
        if (
            "flights" not in m
        ):  # a path saved before flights existed is the mission's first flight (R-MSN-10)
            m["flights"] = [_flight_from_path(m["path"])] if m["path"] else []
        media = m["media"] = [x for x in _media_of(m) if isinstance(x, dict)]
        photos = sum(1 for x in media if x.get("kind") == "photo")
        videos = sum(1 for x in media if x.get("kind") == "video")
        geotagged = sum(1 for x in media if x.get("lat") is not None and x.get("lon") is not None)
        out.append(
            {
                **m,
                "photo_count": photos,
                "video_count": videos,
                "media_count": len(media),
                "geotagged_count": geotagged,
            }
        )
    out.sort(key=lambda m: m.get("created_at", ""), reverse=True)
    return {"ok": True, "missions": out}


@_says_when_unreadable()
def get_import_folder():
    state = _load_state()
    remembered = str(state.get("import_folder") or "").strip()
    return {
        "ok": True,
        "folder": remembered or settings.MISSIONS_DEFAULT_IMPORT_FOLDER,
        "is_default": not remembered,
    }


@_says_when_unreadable()
def set_import_folder(folder, until=None):
    folder = str(folder or "").strip().strip('"')
    if not folder:
        return {"ok": False, "error": "Give a folder path."}
    with _lock_to_save(until):
        state = _load_state()
        state["import_folder"] = folder
        saved = _save_state(state)
    if not saved:
        return {
            "ok": False,
            "error": "Could not save that folder. Check that the data folder can be written.",
        }
    return {"ok": True, "folder": folder}


# --- flight path ------------------------------------------------------------------------------------------------
MISSIONS_PATH_MAX_POINTS = (
    2000  # a generous cap; the card's own "Add path point" button is the realistic limit
)


@_says_when_unreadable()
def set_path(mission_id, points, until=None):
    """Replaces a mission's flight path with `points` (a list of {lat, lon}), wholesale — the card always sends
    the whole accumulated path, not a partial append, so there is one source of truth and no merge logic. The
    mission's own single point (its "home"/primary point, set at creation) is untouched."""
    if not isinstance(points, list):
        return {"ok": False, "error": "The path must be a list of points."}
    if len(points) > MISSIONS_PATH_MAX_POINTS:
        return {
            "ok": False,
            "error": f"A path can have at most {MISSIONS_PATH_MAX_POINTS} points.",
        }
    clean = []
    for p in points:
        if not isinstance(p, dict):
            return {"ok": False, "error": "Each path point must be {lat, lon}."}
        point = _map_point(p.get("lat"), p.get("lon"))
        if point is None:
            return {
                "ok": False,
                "error": "Each path point needs a latitude from -90 to 90 and a longitude from -180 to 180.",
            }
        clean.append({"lat": point[0], "lon": point[1]})
    with _lock_to_save(until):
        state = _load_state()
        mission = _find_mission(state, mission_id)
        if not mission:
            return {"ok": False, "error": "That mission was not found."}
        mission["path"] = clean
        saved = _save_state(state)
    if not saved:
        return {
            "ok": False,
            "error": "Could not save the path. Check that the data folder can be written.",
        }
    return {"ok": True, "path": clean}


# --- planned flights --------------------------------------------------------------------------------------------
def _flight_from_path(path):
    """A flight made from an old path of {lat, lon} points, with the planner's usual values."""
    flight = flight_plan.new_flight(drone_model.default_name(features.saved_config()))
    flight["waypoints"] = [flight_plan.new_waypoint(p["lat"], p["lon"]) for p in path]
    return flight


@_says_when_unreadable()
def set_flights(mission_id, flights, until=None):
    """Replace a mission's planned flights, wholesale. This is the explicit save (R-MSN-07).

    A flight that breaks a rule is refused with the reason, and the flights already kept stay. A flight
    of fewer than 2 waypoints is a plan still being made: it is kept, and only an export refuses it.
    """
    if not isinstance(flights, list) or not all(isinstance(f, dict) for f in flights):
        return {"ok": False, "error": "The flights must be a list of flights."}
    for number, flight in enumerate(flights, start=1):
        errors = flight_plan.check_flight(flight, for_export=False)["errors"]
        if errors:
            return {"ok": False, "error": f"Flight {number}: " + " ".join(errors)}
    with _lock_to_save(until):
        state = _load_state()
        mission = _find_mission(state, mission_id)
        if not mission:
            return {"ok": False, "error": "That mission was not found."}
        mission["flights"] = flights
        saved = _save_state(state)
    if not saved:
        return {
            "ok": False,
            "error": "Could not save the flights. Check that the data folder can be written.",
        }
    return {"ok": True, "flights": flights}


CONTROLLER_STEPS = [
    "Back up the controller's mission folder first: copy it to a safe place on the laptop.",
    "In DJI Fly on the controller, make a throwaway waypoint mission and save it.",
    "Find that throwaway mission's file in the controller's waypoint folder (the newest one).",
    "Copy the flight file over it, using the same name as the throwaway's file.",
    "Open the mission in DJI Fly and check every waypoint on the map before you fly.",
    "Khadijah never writes to the controller. You copy the file yourself.",
]


@_says_when_unreadable()
def export_flights(mission_id):
    """Write each flight of the mission as its own file inside the mission's folder (R-MSN-22 to 24).

    Nothing is overwritten. The result has the files and the plain steps for the controller.
    """
    state = _load_state()
    mission = _find_mission(state, mission_id)
    if not mission:
        return {"ok": False, "error": "That mission was not found."}
    flights = mission.get("flights")
    if flights is None:
        # The same clean path the list shows: a bad point saved by older code is left out.
        path = _good_points(mission.get("path"))
        flights = [_flight_from_path(path)] if path else []
    if not flights:
        return {"ok": False, "error": "This mission has no flight to export. Plan a flight first."}
    for number, flight in enumerate(
        flights, start=1
    ):  # every flight is checked before any is written
        errors = (
            flight_plan.check_flight(flight)["errors"]
            if isinstance(flight, dict)
            else ["That is not a flight."]
        )
        if errors:
            return {"ok": False, "error": f"Flight {number}: " + " ".join(errors), "files": []}
        try:
            drone_model.code_for(flight, features.saved_config())
        except ValueError as err:
            return {"ok": False, "error": str(err), "files": []}
    name = _safe_name(mission["name"])
    folder = os.path.join(settings.MISSIONS_ROOT, mission["date"], name, "Flights")
    files = []
    try:
        for number, flight in enumerate(flights, start=1):
            files.append(flight_kmz.write_kmz(flight, folder, f"{name} flight {number}"))
    except ValueError as err:
        return {"ok": False, "error": str(err), "files": files}
    except OSError:
        return {
            "ok": False,
            "error": "Could not write the flight file. Check the Missions folder.",
            "files": files,
        }
    return {"ok": True, "files": files, "folder": folder, "steps": CONTROLLER_STEPS}


# --- footage that stands in a mission's folder but on no list ----------------------------------------------------
def _files(count):
    return f"{count} file" + ("" if count == 1 else "s")


def _record(path, kind, shot_at=None):
    """The list's entry for the footage at `path`; `shot_at` is a video's date when it is already known."""
    if kind == "photo":
        lat, lon, taken_at = read_exif_gps_time(path)
    else:
        lat, lon, taken_at = None, None, shot_at or video_taken_at(path)
    return {
        "name": os.path.basename(path),
        "kind": kind,
        "lat": lat,
        "lon": lon,
        "taken_at": taken_at.isoformat() if taken_at else None,
        "path": path,
        "imported_at": _now_iso(),
    }


def _mission_dir(mission):
    return os.path.join(settings.MISSIONS_ROOT, mission["date"], _safe_name(mission["name"]))


def _folder_is_shared(state, mission):
    """True when another mission has the same date and folder name, so both file into one folder."""
    here = os.path.normcase(_mission_dir(mission))
    return any(
        os.path.normcase(_mission_dir({"name": "", "date": "", **m})) == here
        for m in state["missions"]
        if isinstance(m, dict) and m is not mission and isinstance(m.get("date"), str)
    )


def _place(path):
    """Where footage stands under the Missions folder: (date, mission, Photos or Video, name), letter case aside.

    The Missions folder itself is left out: it moves with the app, and an old entry keeps the old place.
    """
    return tuple(os.path.normcase(os.path.normpath(str(path or ""))).split(os.sep)[-4:])


def _held(path):
    """True when another program holds the file, as one still writing it does."""
    try:
        open_for_delete(path)
    except OSError:
        return True
    return False


def _look_in_folders(state, mission):
    """(unlisted, copies): the mission's own footage that is in no list, as (path, kind), and the
    copies that still have the import's temporary name, as (path, full size or not). Footage still
    being written is left out. A copy never is: the caller holds the lock, so no import writes one.
    """
    on_list = {
        _place(entry.get("path"))
        for m in state["missions"]
        for entry in _media_of(m)
        if isinstance(entry, dict)
    }
    unlisted, copies = [], []
    for sub in ("Photos", "Video"):
        folder = os.path.join(_mission_dir(mission), sub)
        if not os.path.isdir(folder):
            continue
        for name in sorted(os.listdir(folder), key=str.casefold):
            path = os.path.join(folder, name)
            part, kind = mission_copy.PART.fullmatch(name), _media_kind(name)
            if not (part or kind) or _place(path) in on_list:
                continue
            if part:
                copies += _copy_seen(mission_copy.long_path(path), int(part["size"]))
            elif os.path.isfile(path) and not _held(path):
                unlisted.append((path, kind))
    return unlisted, copies


def _copy_seen(path, size):
    """[(path, full size or not)] for the copy at `path` of an original of `size` bytes.

    [] when no file is there. One that cannot be looked at is in the list, with None.
    """
    try:
        seen = os.lstat(path)
    except FileNotFoundError:
        return []
    except OSError as e:
        warn_once(log, "missions look at a copy", e)
        return [(path, None)]
    return [(path, seen.st_size == size)] if stat.S_ISREG(seen.st_mode) else []


def _part_of(path):
    """The name, size and date in a temporary name: those of the one original it belongs to."""
    return mission_copy.PART.fullmatch(os.path.basename(path))


def _without_original(copies, scanned):
    """The `copies` whose original is not among the `scanned` files, whatever their number."""
    in_hand = set()
    for path in scanned if copies else ():
        try:
            seen = os.stat(path)
        except OSError:
            continue  # gone since the scan: not in hand
        name = os.path.normcase(os.path.basename(path))
        in_hand.add((name, str(seen.st_size), str(seen.st_mtime_ns)))

    def original(path):
        part = _part_of(path)
        return os.path.normcase(part["name"]), part["size"], part["stamp"]

    return [(path, full) for path, full in copies if original(path) not in in_hand]


def _is_gone(path):
    """True only when nothing stands at `path`; one that cannot be looked at is not gone."""
    try:
        os.lstat(path)
    except FileNotFoundError:
        return True
    except OSError as e:
        warn_once(log, "missions look at a copy", e)
    return False


def _copies_notes(base_dir, copies, stayed=()):
    """What the page says of copies under a temporary name: a list of one note, or [] for none.

    `copies` are those whose original is not in the import folder; `stayed` are the paths of those
    that an import just now could not prove to be of no use.
    """
    paths = list(dict.fromkeys([path for path, _ in copies] + list(stayed)))
    if not paths:
        return []
    films = ", ".join(dict.fromkeys(_part_of(path)["name"] for path in paths))
    if len(paths) > 1:
        return [
            f"{len(paths)} copies from earlier imports are still under temporary names in "
            f"{base_dir}, of: {films}. Each may hold something that is nowhere else, "
            "so nothing touched them."
        ]
    if not copies:
        return [
            f"A copy of {films} from an earlier import is still under a temporary name, "
            f"{paths[0]}. It may hold something that is nowhere else, so nothing touched it."
        ]
    kind, worth = {
        True: ("A full-size, possibly whole", "the only one"),  # only its size was looked at
        False: ("An unfinished", "all that is left of it"),
        None: ("A", "the only one"),
    }[copies[0][1]]
    return [
        f"{kind} copy of {films} was left under a temporary name, {paths[0]}. "
        f"Its original is not in the import folder, so it may be {worth}. Nothing touched it."
    ]


def _list_again(state, mission, scanned):
    """Add to the mission's list the footage that stands in its own folders and is in no list.

    Return (saved, notes, copies). An import cut off between a move and its save leaves such a
    file. Nothing is moved, renamed or removed. The list is saved only when something was added:
    `saved` tells whether that worked, and is None when there was nothing to save. In a folder that
    two missions share nothing is added: nobody can say whose the file is. `notes` are
    plain sentences for the page; `copies` are for _copies_notes(). The caller holds the lock.
    """
    try:
        unlisted, copies = _look_in_folders(state, mission)
    except OSError as e:
        warn_once(log, "missions look in the mission's folder", e)
        note = "This mission's folder could not be checked for files missing from its list."
        return None, [note], []
    copies = _without_original(copies, scanned)
    if not unlisted:
        return None, [], copies
    if _folder_is_shared(state, mission):
        note = (
            f"{_files(len(unlisted))} in this mission's folder {'is' if len(unlisted) == 1 else 'are'} "
            f"on no list: {', '.join(os.path.basename(path) for path, _ in unlisted)}. Another mission "
            "with the same name and date uses that folder too, so nobody can say whose it is. "
            f"Nothing was changed. The folder is {_mission_dir(mission)}."
        )
        return None, [note], copies
    mission["media"] = _media_of(mission) + [_record(path, kind) for path, kind in unlisted]
    mission["folder"] = _mission_dir(mission)
    saved = _save_state(state)
    many = f"{_files(len(unlisted))} in this mission's folder {'was' if len(unlisted) == 1 else 'were'} not on its list"
    if saved:
        note = f"{many}, and {'is' if len(unlisted) == 1 else 'are'} on it now."
    else:
        note = f"{many}, and the list could not be saved."
    return saved, [note], copies


def _list_again_at_a_look(mission_id, scanned):
    """The same repair for the preview; return its notes. It never waits for a running import, and never stops the
    look: a failure becomes a note."""
    if not _lock.acquire(blocking=False):
        return ["This mission's list was not checked, because an import or a save is running."]
    try:
        state = _load_state()
        mission = _find_mission(state, mission_id)
        if not mission:
            return []
        _, notes, copies = _list_again(state, mission, scanned)
        return notes + _copies_notes(_mission_dir(mission), copies)
    except _ListUnreadable as e:  # it could be read a moment ago
        return [str(e)]
    except Exception as e:  # whatever went wrong here, the look itself is good
        warn_once(log, "missions list repair at a look", e)
        return ["This mission's list could not be checked."]
    finally:
        _lock.release()


# --- import: preview, then confirm -----------------------------------------------------------------------------
@_says_when_unreadable()
def preview_sync(mission_id, folder):
    folder = os.path.expanduser(str(folder or "").strip().strip('"'))
    state = _load_state()  # first: an unreadable list is told whether the folder is there or not
    if not folder or not os.path.isdir(folder):
        out = {"ok": False, "error": "That import folder does not exist on this computer."}
        # After a cut-off import the card is often pulled out: the mission's list is mended all the same.
        notes = _list_again_at_a_look(mission_id, [])
        if notes:
            out["warning"] = " ".join(notes)
        return out
    mission = _find_mission(state, mission_id)
    if not mission:
        return {"ok": False, "error": "That mission was not found."}

    matched, unmatched, scanned = [], [], []
    for path, kind in iter_media_files(folder):
        scanned.append(path)
        rel = os.path.relpath(path, folder)
        if kind == "photo":
            lat, lon, taken_at = read_exif_gps_time(path)
        else:
            lat, lon, taken_at = None, None, video_taken_at(path)
        file_date = taken_at.strftime("%Y-%m-%d") if taken_at else None
        ok, by, dist_km = _match(lat, lon, file_date, mission)
        entry = {
            "name": os.path.basename(path),
            "rel": rel,
            "kind": kind,
            "lat": lat,
            "lon": lon,
            "taken_at": taken_at.isoformat() if taken_at else None,
        }
        if ok:
            entry["matched_by"] = by
            matched.append(entry)
        else:
            if by == "none":
                entry["reason"] = "No GPS tag and no readable date."
            elif by == "gps" and dist_km <= settings.MISSIONS_GPS_MAX_KM:
                # The place fits, so the date is what refused it.
                entry["reason"] = (
                    f"The place fits, but the file date {file_date} is too far from the mission date {mission['date']}."
                )
            elif by == "gps":
                entry["reason"] = f"{round(dist_km, 1)} km from the mission's point."
            else:
                entry["reason"] = (
                    f"File date {file_date or 'unknown'} does not match the mission date {mission['date']}."
                )
            unmatched.append(entry)
    out = {
        "ok": True,
        "mission_id": mission_id,
        "mission_name": mission["name"],
        "folder": folder,
        "matched": matched,
        "unmatched": unmatched,
    }
    notes = _list_again_at_a_look(mission_id, scanned)
    if notes:
        out["warning"] = " ".join(notes)
    return out


def _move_one(rel, src_path, kind, base_dir):
    """Move one ticked file into the mission's folder.

    Return (its row for the page, its list entry, what became of it); the last two are None when it
    did not move.
    """
    name = os.path.basename(src_path)
    dest_dir = os.path.join(base_dir, "Photos" if kind == "photo" else "Video")
    # A video's capture time is its file date: read from the original before it moves, so a
    # drive that refuses the copy's date cannot lose it.
    shot_at = video_taken_at(src_path) if kind == "video" else None
    made = []
    try:
        made = mission_copy.make_folders(dest_dir)
        moved = mission_copy.move_file(src_path, dest_dir, name)
    except OSError as e:
        warn_once(log, "missions move", e)
        mission_copy.remove_empty(made)  # a failed move leaves no empty Photos or Video folder
        return {"name": rel, "ok": False, "error": str(e)}, None, None
    dest_path = os.path.join(dest_dir, moved.name)
    row = {"name": rel, "ok": True, "dest": dest_path, "renamed": moved.name != name}
    return row, _record(dest_path, kind, shot_at), moved


def _left_alone_notes(went):
    """What the page says of originals that were not deleted: one note for each reason.

    `went` holds (path under the import folder, what became of it) for every file that moved.
    """
    notes = []
    changed = [rel for rel, moved in went if moved.original == mission_copy.CHANGED]
    if changed:
        place = "its place" if len(changed) == 1 else "the place of each"
        notes.append(
            f"Copied into the mission's folder: {', '.join(changed)}. But another file stands in "
            f"{place} in the import folder now, and it was not touched."
        )
    unreadable = [rel for rel, moved in went if moved.original == mission_copy.UNREADABLE]
    if unreadable:
        notes.append(
            f"Copied into the mission's folder: {', '.join(unreadable)}. But in the import folder "
            "the original could not be read again or could not be deleted, so it was left there."
        )
    return notes


def _still_there(folder, paths):
    """How many of `paths` still stand in the import `folder`; None when that cannot be seen."""
    count = 0
    try:
        for path in paths:
            try:
                os.stat(path)
                count += 1
            except FileNotFoundError:
                continue  # not there, if the folder itself can be reached
        os.stat(folder)
    except OSError as e:
        warn_once(log, "missions look at what is left", e)
        return None
    return count


def _stopped_note(moved, left, base_dir, shared):
    """What the page says when the list could not be saved and the import stopped.

    `left` is the number of files still in the import folder, or None when that could not be seen.
    `shared`: another mission uses the folder too, so _list_again() names a file and adds none.
    """
    what = f"{_files(moved)} {'was' if moved == 1 else 'were'} moved to {base_dir}"
    if left is None:
        what += (
            ". The import folder can no longer be reached or read, so what is left there was not "
            "counted. Nothing was done to the files not moved."
        )
    else:
        verb = "was" if left == 1 else "were"
        what += f", and {_files(left)} {verb} left in the import folder."
    later = (
        "names any moved file its list is missing, but does not add it, because another mission "
        "with the same name and date uses that folder too"
        if shared
        else "adds any moved file its list is missing"
    )
    return (
        f"The import stopped, because the mission's list could not be saved. {what} "
        f"The next look or import for this mission {later}. "
        "Check that the data folder can be written."
    )


@_says_when_unreadable("results")
def confirm_sync(mission_id, folder, names):
    folder = os.path.expanduser(str(folder or "").strip().strip('"'))
    if not folder or not os.path.isdir(folder):
        return {
            "ok": False,
            "results": [],
            "error": "That import folder does not exist on this computer.",
        }
    # Keyed by the path under the folder, as the preview lists it: a drone card's subfolders often reuse a file name.
    # Only keys built here can match, so a name sent by the page can never reach outside the scanned folder.
    found = {}
    for path, kind in iter_media_files(folder):
        found[os.path.relpath(path, folder)] = (path, kind)

    results, went = [], []
    with _lock:
        state = _load_state()
        mission = _find_mission(state, mission_id)
        if not mission:
            return {"ok": False, "results": [], "error": "That mission was not found."}
        base_dir = _mission_dir(mission)
        saved, notes, copies = _list_again(state, mission, [path for path, _ in found.values()])
        ticked = list(dict.fromkeys(str(name) for name in names or []))  # listed twice moves once
        if saved is None:
            # Before the first file: a list that cannot be saved then moves none at all.
            saved = not any(rel in found for rel in ticked) or _save_state(state)
        for rel in ticked:
            if rel not in found:
                row = {
                    "name": rel,
                    "ok": False,
                    "error": "Not found in that folder (it may have moved).",
                }
            elif not saved:
                row = {
                    "name": rel,
                    "ok": False,
                    "error": "Left where it was: the mission's list could not be saved, so the import stopped.",
                }
            else:
                row, entry, became = _move_one(rel, *found[rel], base_dir)
                if entry:
                    went.append((rel, became))
                    mission["media"] = _media_of(mission) + [entry]
                    mission["folder"] = base_dir  # only a folder that now holds footage
                    # After every file: a stop leaves at most this one off the list.
                    saved = _save_state(state)
            results.append(row)
    notes += _left_alone_notes(went)
    # A copy kept beside one film may since have been used for its namesake of that size and date.
    stayed = [path for _, became in went for path in became.leftovers if not _is_gone(path)]
    notes += _copies_notes(base_dir, copies, stayed)
    moved = sum(row["ok"] for row in results)
    if not saved:
        # What did not move may still be in the import folder, and so is an original left alone.
        left = [row["name"] for row in results if not row["ok"] and row["name"] in found]
        left += [rel for rel, became in went if became.original != mission_copy.GONE]
        still = _still_there(folder, [found[rel][0] for rel in left])
        notes.append(_stopped_note(moved, still, base_dir, _folder_is_shared(state, mission)))
    out = {"ok": True, "results": results, "moved": moved, "folder": base_dir}
    if notes:
        out["warning"] = " ".join(notes)
    return out


# --- async entry points the routes call --------------------------------------------------------------------------
async def preview(mission_id, folder):
    return await asyncio.to_thread(preview_sync, mission_id, folder)


async def confirm(mission_id, folder, names):
    """Run the import beside the main loop, as a task of its own: a stop that cuts off the page's
    request leaves it running, and finish_imports() still knows of it."""
    work = asyncio.create_task(asyncio.to_thread(confirm_sync, mission_id, folder, names))
    _imports.add(work)
    work.add_done_callback(_imports.discard)
    return await asyncio.shield(work)


async def finish_imports():
    """Wait until every import that runs has moved its last file (Ctrl+C or Ctrl+Break in her window)."""
    if _imports:
        log.info("A drone import is still moving files; she ends when it is done.")
        await asyncio.gather(*_imports, return_exceptions=True)


async def save(call, *args):
    """Run one of the four saving calls beside the main loop; its time to wait starts now.

    So one that waited too long for a free thread is refused too. asyncio.wait_for would not do:
    it could say that nothing was saved while the thread is saving.
    """
    until = time.monotonic() + SAVE_WAIT_SECONDS
    return await asyncio.to_thread(call, *args, until=until)
