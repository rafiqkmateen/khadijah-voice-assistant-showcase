r"""The page's public mode: first-time setup, the plan page, Settings of a plain install.

One job: what each route does when the page serves a person's own install (the installer's
setup page, item 26). Every function takes the running session `srv` (server.SetupServer) and
reads and sets its state; the HTTP, the guard and the session's life are server.py's, the owner's
own pieces are owner_mode.py's.

Routes this mode answers (docs/project/setup-page-build.md): GET /api/catalog, /api/places?q=,
/api/teams?league=, /api/cinemas, POST /api/check-key, /api/progress, /api/finish, /api/bye,
GET /api/open (the request an open tab holds), and
POST /api/backdrop?place=&name= (one photo or video's own bytes, streamed to <folder>\backdrops-in
a chunk at a time; Finish confirms them), /api/assistant-photo?name= (jpg, png or webp, PHOTO_MAX,
checked by its first bytes, kept under a fixed name until Finish), /api/picture-name (a still the
page made, sent to the person's own AI for a short name; the key is never logged or sent back),
/api/sports-teams (any league through first_run.league_teams, key only in Highlightly's header).
Never a key in a reply, a log or a file. The catalog carries "screens", "notice", "saved_state"
(the saved config.json in the page's shape, never a page's unfinished progress), "voice_saved",
"cinema_saved", "calendar_links" (a count, never an address), "backdrops_now",
"own_names" (choices.section_names), "backdrop_uploads", "assistant_photo", "city_record"
(city_record.for_catalog; None: hidden).

List first (R-INS-49): the page opens twice. `plan_dir` is the first time, before anything is
copied, downloaded or installed: it reads the install folder (an earlier install's choices) but
never writes there; the progress goes to the plan folder, backdrops, photo and Finish are refused,
and POST /api/plan-done (the Install button on "Have these ready") keeps the choices and closes
it. `planned` is the second time, after the install: the page opens at Connect with the plan's
choices and never shows the list again.
"""

import json
import math
import os
import shutil

import first_run
import process_media
from setup_page import places

from . import choices, choices_computer, city_record, keys, uploads

# install.ps1 Get-PlanDir: %TEMP%\<this>\<install folder's own name> holds the plan's choices
PLAN_ROOT_NAME = "Personal-Assistant-setup-plan"


def plan_folder_for(folder, plan_root):
    """Give this install's plan folder under plan_root, as install.ps1 Get-PlanDir names it.

    None when the install folder has no name of its own (a drive root or nothing), so the
    whole plan root, which holds other installs' plans, is never named.
    """
    leaf = os.path.basename(str(folder or "").rstrip("\\/"))
    if not leaf or not plan_root or leaf in (".", "..") or ":" in leaf:
        return None
    return os.path.join(plan_root, leaf)


def plan_root():
    r"""Give %TEMP%\Personal-Assistant-setup-plan, the folder install.ps1 keeps plans in."""
    import tempfile

    return os.path.join(os.environ.get("TEMP") or tempfile.gettempdir(), PLAN_ROOT_NAME)


def builtin_teams(sport, league):
    """Return the built-in teams of the league a saved team's words point to (R-VLC-17)."""
    leagues = first_run.sports_module("sports_leagues")
    entry = leagues.league_for(sport, league)
    if not entry:
        return []
    return [{"name": t["name"], "id": str(t["id"]),
             "abbreviation": str(t.get("abbreviation") or "")}
            for t in leagues.builtin_teams(entry["key"])]


def defaults(srv, find_places, teams_fn, cinemas_fn):
    """Set the three lookups the session uses: the given stand-ins, else the real ones."""
    srv.find_places = find_places or (lambda text: places.find_places(text))
    # teams_fn(sport, league): the built-in teams of NFL, MLB, NBA and NHL (R-VLC-17), with no
    # request; the leagues read with the key go through POST /api/sports-teams
    srv.teams_fn = teams_fn or builtin_teams
    srv.cinemas_fn = cinemas_fn or (lambda lat, lon: first_run.lookup_cinemas(lat, lon))


def prepare(srv, keep_uploads):
    """Start Settings from config.json, never from progress an earlier page left.

    A page opened once more after a closed one (keep_uploads) keeps the files sent to that one.
    """
    if srv.settings:
        try:
            os.remove(os.path.join(srv.folder, "data", choices.PROGRESS_FILE))
        except OSError:
            pass
    if not srv.plan_dir and not keep_uploads:
        try:  # a file sent to an earlier page that was never finished is not kept
            process_media.clear_uploads(srv.folder)
        except OSError:
            pass


def save_plan(srv, picked):
    """Keep the plan page's choices in the plan folder (Install on "Have these ready")."""
    choices.save_progress(srv.progress_folder, picked)  # ValueError when a key is in them
    srv.plan_saved = True


def progress(srv):
    """Give the page's saved progress, else the saved settings (Setup run again), else None."""
    path = os.path.join(srv.progress_folder, "data", choices.PROGRESS_FILE)
    try:
        with open(path, encoding="utf-8") as f:
            kept = json.load(f)
    except FileNotFoundError:  # Setup run again: start from the saved settings, if any
        return choices.saved_progress(srv.folder,
                                     key_saved=srv.key_saved and (lambda n: saved(srv, n)))
    except (OSError, ValueError):
        return None
    return kept if isinstance(kept, dict) else None


def saved(srv, name):
    """Tell whether this copy's store holds a key; a store that cannot be read says no."""
    if srv.key_saved is None:
        return False
    try:
        return bool(srv.key_saved(name))
    except Exception:  # boundary: an unreadable store counts as nothing saved
        return False


def links(srv):
    """Give the number of calendar addresses saved; 0 when none, or the store cannot be read."""
    if srv.links_saved is None:
        return 0
    try:
        count = srv.links_saved()
    except Exception:  # boundary: an unreadable store counts as nothing saved
        return 0
    return count if isinstance(count, int) and not isinstance(count, bool) else 0


def catalog(srv, city):
    """Give the public catalog plus what this copy has saved (names and counts, never a key)."""
    reply = choices.catalog(city, srv.assistant_name)
    reply["assistant_name"] = srv.assistant_name
    reply["settings"] = srv.settings
    reply["plan"] = bool(srv.plan_dir)  # before install: ends at "Have these ready"
    reply["planned"] = srv.planned  # after install: opens at Connect, no list again
    reply["keys_saved"] = [n for n in choices.STORED_KEYS if saved(srv, n)]  # names only
    reply["calendar_links"] = links(srv)
    reply["progress"] = progress(srv)
    # R-INS-59: what this copy has saved, from config.json alone (never a page's unfinished
    # progress), so the page marks an answer "Saved" only when it is; None before a save
    reply["saved_state"] = choices.saved_marks_state(srv.folder, key_saved=lambda n: saved(srv, n))
    reply["app_icon"] = choices.saved_icon(srv.folder)  # R-INS-88: "" when none is saved
    if srv.screens_read is None:  # read once a session: Windows is asked only the first time
        srv.screens_read = choices_computer.found_screens()
    reply["screens"] = choices_computer.catalog_screens(srv.folder, srv.screens_read)
    reply["notice"] = first_run.earlier_keys_notice(srv.folder)
    reply["about"] = choices_computer.found_about()
    reply["backdrops_now"] = choices.saved_backdrops(srv.folder)
    reply["own_names"] = choices.section_names(srv.folder)
    # what is already saved, by presence only (never a file's content): said as kept
    reply["voice_saved"] = choices.saved_voice(srv.folder)
    reply["assistant_photo"] = choices.saved_photo(srv.folder)  # R-INS-68
    reply["assistant_photo_upload"] = bool(process_media.photo_waiting(srv.folder))
    reply["cinema_saved"] = choices.saved_cinema(srv.folder)
    reply["node_words"] = choices.saved_node_words(srv.folder)  # R-INS-90: {} when none
    reply["menu_places"] = choices.saved_menu_places(srv.folder)  # step 19: {} when none
    reply["backdrop_uploads"] = {n["key"]: {"name": n["name"], "kind": n["kind"]}
                                 for n in process_media.waiting(srv.folder, "upload")}
    # hidden before the install: there is nothing to save it in yet
    reply["city_record"] = None if srv.plan_dir else city_record.for_catalog(srv.folder)
    return reply


def backdrop(srv, place, name, length, read, light=""):
    """Stream one picked photo or video for a place to disk; (status, reply). No light here."""
    if srv.plan_dir:
        return 409, {"ok": False, "problem": "Backdrops are picked after the install."}
    if not choices.backdrop_key_ok(place):
        return 400, {"ok": False, "problem": "That is not a place a backdrop can go."}
    got = uploads.picked(name)
    if got is None:
        return uploads.BAD_FILE[0], dict(uploads.BAD_FILE[1])
    name, kind = got
    full = uploads.room_problem(srv.folder, length)
    if full:
        return full
    process_media.store_upload(srv.folder, place, name,
                               uploads.chunks(srv, length, read, process_media.CHUNK))
    srv.log("a backdrop file arrived")
    return 200, {"ok": True, "place": place, "name": name, "kind": kind}


def photo(srv, name, length, read):
    """Keep the assistant's photo's bytes until Finish (R-INS-68); (status, reply)."""
    if srv.plan_dir:
        return 409, {"ok": False, "problem": "The photo is picked after the install."}
    name = choices.clean_text(name, choices.BACKDROP_NAME_MAX)
    if not name or process_media.photo_end(name) is None:
        return 415, {"ok": False, "problem": "Pick a photo: .jpg, .jpeg, .png or .webp."}
    try:
        process_media.store_photo(srv.folder, name,
                                  uploads.chunks(srv, length, read, process_media.CHUNK))
    except ValueError:
        return 415, {"ok": False, "problem": "That file is not a .jpg, .png or .webp photo."}
    srv.log("the assistant's photo arrived")
    return 200, {"ok": True, "name": name}


def places_for(srv, text):
    """Places that match what was typed; nothing before TYPED_MIN letters."""
    text = str(text or "").strip()
    if len(text) < places.TYPED_MIN:
        return {"places": [], "problem": ""}
    found = srv.find_places(text)
    return found if isinstance(found, dict) else {"places": [], "problem": places.NO_LOOKUP}


def _league(league_key):
    """Return the sports league the key names, or None."""
    return next((lg for lg in first_run.SPORTS_LEAGUES if lg["key"] == league_key), None)


def teams(srv, league_key):
    """GET /api/teams: a built-in league's teams, with no key and no request (R-VLC-17).

    Works before the install too. A league read with the key answers "needs-key-route" and sends
    nothing (the page asks POST /api/sports-teams instead).
    """
    league = _league(league_key)
    if league is None:
        return first_run.teams_answer(league_key, why="unknown-league")
    if not league.get("builtin"):
        return first_run.teams_answer(league_key, why="needs-key-route")
    try:
        found = srv.teams_fn(league["sport"], league["league"])
        teams_list = [{"name": str(t["name"]), "id": str(t["id"]),
                       "abbreviation": str(t.get("abbreviation") or "")} for t in found]
    except Exception:  # boundary: an odd list: the page says so
        return first_run.teams_answer(league_key, why="unreadable")
    return first_run.teams_answer(league_key, teams_list, "" if teams_list else "empty")


def sports_teams(srv, league_key, typed, again):
    """POST /api/sports-teams: one league's teams, read with the key (R-VLC-14, R-VLC-18).

    The typed key, else the one this copy's store holds; it goes only in Highlightly's header and
    is never logged, kept or sent back. Counted and saved in the install's own data folder. Called
    only after the install and before a save. A typed key is tried even while the saved one is
    marked refused (audit finding 1).
    """
    key = typed.strip() if isinstance(typed, str) else ""
    new_key = bool(key)
    league = _league(league_key)
    if not key and league is not None and not league.get("builtin"):
        reader = srv.secret_reader or first_run.secret_reader_for(srv.folder)
        try:
            key = reader(first_run.HIGHLIGHTLY_KEY) or ""
        except Exception:  # boundary: a store that cannot be read: no saved key
            key = ""
    try:
        return first_run.league_teams(league_key, typed_key=key, again=again,
                                      folder=srv.folder, new_key=new_key)
    except Exception:  # boundary: a list that fails is said, never a crash
        return first_run.teams_answer(league_key, why="unreadable")


NO_CITY = "Pick your city first, so its cinemas can be listed."
# true for a position never known, one just emptied, and one still saved in the file (R-STP-51)
NO_POSITION = ('The box "Position (for the weather)" on the step Your city is empty, so the '
               "cinemas near your city cannot be listed. To list them, fill in the box, for "
               "example with 51.5, -0.12.")


def cinemas(srv, lat, lon):
    """Give the cinemas near a position, else near the place the saved progress holds."""
    if lat is None or lon is None:
        place = (progress(srv) or {}).get("place")
        place = place if isinstance(place, dict) else {}
        lat, lon = place.get("latitude"), place.get("longitude")
    try:
        lat, lon = first_run.finite_number(float(lat)), first_run.finite_number(float(lon))
    except (TypeError, ValueError, OverflowError):  # OverflowError: too large for a float
        lat = lon = None
    if lat is None or lon is None:
        place = (progress(srv) or {}).get("place")
        name = place.get("name") if isinstance(place, dict) else None
        named = isinstance(name, str) and name.strip()
        return {"cinemas": [], "problem": NO_POSITION if named else NO_CITY}
    if abs(lat) > 90 or abs(lon) > 180:
        return {"cinemas": [], "problem": "Your city's position is not a real one."}
    try:
        found = srv.cinemas_fn(lat, lon)
    except Exception:  # boundary: no internet or an odd answer: the page says so
        return {"cinemas": [], "problem": "The cinema list could not be reached just now."}
    return {"cinemas": list(found),
            "problem": "" if found else "No cinema was found near your city."}


def finish(srv, body):
    """Check and save the page's choices and keys publicly; the reply never holds a key."""
    picked, given = body.get("choices"), body.get("keys") or {}
    reply = {"ok": False, "saved": [], "missing": [], "problems": [], "notes": [],
             "not_saved": [], "settings_saved": False}  # the names the page gets from the save
    if srv.plan_dir:  # nothing is saved in the install folder before the install
        reply["problems"] = ["Keys and the rest are saved after the install."]
        return reply
    if not isinstance(given, dict):
        reply["problems"] = ["The keys could not be read."]
        return reply
    clean, problems = choices.validate(picked)
    if problems:
        reply["problems"] = problems
        return reply
    # Setup 1.1.2 (R1): one ticked AI needs its key, typed now or saved in this copy's store
    named = [keys.KEY_NAMES.get(a, "") for a in clean["ai_services"]]
    if not any((isinstance(given.get(n), str) and given[n].strip()) or saved(srv, n)
               for n in named if n):
        reply["problems"] = [choices.no_ai_key_words(clean["ai_services"])]
        return reply
    results = []
    for service in clean["ai_services"]:  # every ticked AI's key typed this time
        ai_key = given.get(keys.KEY_NAMES.get(service, ""))
        if not (isinstance(ai_key, str) and ai_key.strip()):
            continue
        checked = srv.check_key({"service": service, "key": ai_key})
        if checked["result"] == "rejected":
            reply["key_check"] = "rejected"
            reply["problems"] = [checked["words"]]
            return reply  # a refused AI key saves nothing
        results.append(checked["result"])
    if results:
        # one that could not be checked is said; the page then says it was not checked
        reply["key_check"] = results[0] if len(set(results)) == 1 else "not_checked"
    result = choices.save(srv.folder, picked, given, store_secret=srv.store_secret,
                          store_file_secret=srv.store_file_secret, voice=body.get("voice"),
                          key_saved=srv.key_saved and (lambda n: saved(srv, n)), log=srv.log)
    reply.update({k: result.get(k, reply[k]) for k in reply})
    if reply["ok"]:  # saved: the progress kept for a reload is no longer needed
        try:
            os.remove(os.path.join(srv.folder, "data", choices.PROGRESS_FILE))
        except OSError:
            pass
        forget_plan(srv)
    return reply


def forget_plan(srv):
    """Remove this install's plan folder (choices only, never a key or a file sent)."""
    plan = plan_folder_for(srv.folder, srv.plan_root)
    if plan and os.path.isdir(plan):
        shutil.rmtree(plan, ignore_errors=True)
        srv.log("the choices an earlier Setup left were removed")


def _real(value):
    """Give the same data with None for each number that is no number (NaN, Infinity)."""
    if isinstance(value, dict):
        return {k: _real(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_real(v) for v in value]
    return None if isinstance(value, float) and not math.isfinite(value) else value


def as_json(data):
    """Give the text a browser can read; a file changed by hand may hold NaN, which it cannot."""
    try:
        return json.dumps(data, ensure_ascii=False, allow_nan=False)
    except ValueError:
        return json.dumps(_real(data), ensure_ascii=False)
