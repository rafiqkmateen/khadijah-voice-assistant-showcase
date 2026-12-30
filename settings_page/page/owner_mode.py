"""The page's owner mode: the owner's own Settings (the private pieces, "k2").

One job: what each route does when the page serves the owner's program (CL-368, R-PRV-45 to
R-PRV-53). Every function takes the running session `srv` (server.SetupServer). It is the public
page with what the owner's program sets in its own code taken out: no plan page, no saved progress
(nothing is written before Finish), no city, cinema or sports lookup, no assistant's photo, no
clean-up of files sent to an earlier page. The catalog adds "k2" (k2_page.catalog), a backdrop is
one file for a place and a light (day or night), and Finish is k2_save.save, which writes only what
changed. A key is never in a reply, a log or a file.
"""

import first_run
import process_media

from . import choices, city_record, k2_media, k2_page, k2_save, uploads

# The owner's own sentences: the public page holds none of them; this mode hands them to the page
# in the catalog ("k2" "words"), and the page says them only when it has them.
OWNER_WORDS = {
    "calendar_left_empty": "Left empty, {name} uses the calendar in your secret address.",
    "name_left_empty": "Left empty, the name stays.",
}

SET_IN_CODE = "This is set in the program's code, so this page does not change it."  # no name


def set_in_code(name):
    """SET_IN_CODE with her saved name when there is one."""
    if not name:
        return SET_IN_CODE
    return f"This is set in {name}'s code, so this page does not change it."


def defaults(srv, find_places, teams_fn, cinemas_fn):
    """Set the lookups the session uses: given stand-ins, else answers that say it is set."""
    srv.find_places = find_places or (
        lambda text: {"places": [], "problem": set_in_code(srv.assistant_name)})
    srv.teams_fn = teams_fn
    srv.cinemas_fn = cinemas_fn


def prepare(srv, keep_uploads):
    """Nothing to clear: the owner's page writes nothing before Finish."""


def save_plan(srv, picked):
    """Refuse: the owner's page has no plan page, so nothing is kept."""
    raise ValueError("Settings has no plan page")


def progress(srv):
    """Give None: the owner's page keeps no progress between visits."""
    return None


def catalog(srv, city):
    """Give the public catalog in Settings mode, filled from the owner's saved settings.

    Plus "k2", the private pieces (k2_page.catalog). Never a key, never her settings.
    """
    reply = choices.catalog(city, srv.assistant_name)
    saved = k2_save.key_saved
    reply.update({
        "assistant_name": srv.assistant_name,
        "settings": True,
        "plan": False,
        "planned": False,
        "keys_saved": [n for n in k2_save.KEY_NAMES if saved(n)],  # names only
        "calendar_links": 0,
        "progress": choices.saved_progress(srv.folder, key_saved=saved),
        "saved_state": choices.saved_marks_state(srv.folder, key_saved=saved),
        "app_icon": choices.saved_icon(srv.folder),  # R-INS-88: "" when none is saved
        "screens": [],
        "notice": "",
        "about": {},
        "backdrops_now": {},
        "voice_saved": choices.saved_voice(srv.folder),
        "assistant_photo": None,
        "assistant_photo_upload": False,
        "cinema_saved": None,
        "backdrop_uploads": {f"{p}-{lt}": {"name": n["name"], "kind": n["kind"]}
                             for (p, lt), n in k2_media.waiting(srv.folder).items()},
        "city_record": city_record.for_catalog(srv.folder),
        "k2": {**k2_page.catalog(srv.folder, srv.khadijah_folder, srv.clips_dir, srv.settings),
                "words": dict(OWNER_WORDS)},
    })
    return reply


def backdrop(srv, place, name, length, read, light=""):
    """Stream one picked photo or video for a place and light to disk; (status, reply)."""
    if place not in k2_page.PLACE_IDS or light not in k2_page.LIGHTS:
        return 400, {"ok": False, "problem": "That is not a place and light a backdrop can go."}
    got = uploads.picked(name)
    if got is None:
        return uploads.BAD_FILE[0], dict(uploads.BAD_FILE[1])
    name, kind = got
    full = uploads.room_problem(srv.folder, length)
    if full:
        return full
    k2_media.store_upload(srv.folder, place, light, name,
                          uploads.chunks(srv, length, read, process_media.CHUNK))
    srv.log("a backdrop file arrived")
    return 200, {"ok": True, "place": place, "light": light, "name": name, "kind": kind}


def photo(srv, name, length, read):
    """Refuse: the assistant's photo is set in the owner's code (R-PRV-49)."""
    return 409, {"ok": False, "problem": set_in_code(srv.assistant_name)}


def places_for(srv, text):
    """Answer a city lookup: the stand-in's answer, else that it is set in the owner's code."""
    found = srv.find_places(str(text or "").strip())
    if isinstance(found, dict):
        return found
    return {"places": [], "problem": set_in_code(srv.assistant_name)}


def teams(srv, league_key):
    """Sports are set in the owner's code (R-PRV-49): no list is read."""
    return first_run.teams_answer(league_key, why="not-installed")


def sports_teams(srv, league_key, typed, again):
    """Sports are set in the owner's code (R-PRV-49): the key is dropped, nothing read."""
    return teams(srv, league_key)


def cinemas(srv, lat, lon):
    """Cinemas are set in the owner's code (R-PRV-49): no list is read."""
    return {"cinemas": [], "problem": set_in_code(srv.assistant_name)}


def finish(srv, body):
    """Save what the owner changed (k2_save.save); the reply never holds a key."""
    return k2_save.save(srv.folder, body.get("choices"), body.get("keys"),
                        khadijah_folder=srv.khadijah_folder, voice=body.get("voice"),
                        clips_dir=srv.clips_dir, settings=srv.settings,
                        key_checker=lambda s, k: srv.check_key({"service": s, "key": k}),
                        media_runner=srv.media_runner, log=srv.log)
