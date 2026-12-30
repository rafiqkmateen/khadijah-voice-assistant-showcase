"""The first-time setup's save: the choices into the settings file and the keys into the store.

save() checks first, then runs first_run's own answers-file run, then does what that run skips: the
screens, the city's newspapers and activities page, the ticks, the pictures, the recording and the
keys (never to a file); a position the person emptied is taken out there too. The owner's Settings
saves through k2_save.save instead.
"""

import json
import os
import sys
import tempfile

import first_run
import personal_path
import process_media

from . import city_record
from .choices_catalog import (
    AI_KEY_NAMES,
    KEY_FILE_NAME,
    NEW_SPORTS_KEY_NOTE,
    NODE_GROUP,
    TOOL_IDS,
    WEBULL_KEYS,
    WEBULL_NODES,
)
from .choices_check import ticked_nodes, to_answers, validate
from .choices_computer import screens_now
from .choices_media import (
    OWN_ROW,
    apply_titles,
    check_voice,
    keep_backdrops,
    keep_icon,
    keep_photo,
    row_name,
    write_voice,
)
from .choices_saved import keep_own
from .choices_text import check_keys
from .choices_words import apply_menu_places, apply_node_words


def _refuse(*args, **kwargs):
    raise RuntimeError("a typed question was asked during the page's save")


def keyfile_text_store(folder):
    """Store the Google key file's text in the app's big-secret store (never on disk).

    As first_run.keyfile_store: a loader whose store name is not this install's own (another
    copy's, or an earlier Setup's shared one) is refused, so nothing goes in under its name.
    """
    def store(name, text):
        if folder not in sys.path:
            sys.path.insert(0, folder)
        from util import config_loader  # the app's own store, as first_run.keyfile_store

        if getattr(config_loader, "SERVICE_NAME", None) != first_run.SERVICE_NAME:
            raise RuntimeError("the app's key store is not this install's own")
        config_loader.store_big_secret(name, text)
    return store


def _needed_keys(clean):
    ais = clean.get("ai_services") or [clean.get("ai_service")]
    needed = [AI_KEY_NAMES.get(a, "anthropic_api_key") for a in ais]
    ticked = set(ticked_nodes(clean))
    if str(clean["answers"].get("voice_engine", "")).lower() == "elevenlabs":
        needed.append("elevenlabs_api_key")
    if clean["calendar"] == "read":
        needed.append("google_calendar_urls")
    if clean["calendar"] == "add":
        needed.append(KEY_FILE_NAME)
    if ticked & set(WEBULL_NODES):
        needed += list(WEBULL_KEYS)
    if "sports-teams" in ticked:  # R-VLC-13: listed as still to add only with Sports Teams
        needed.append(first_run.HIGHLIGHTLY_KEY)
    return needed


def _share_note(text):
    info = json.loads(text)
    address = info.get("client_email") if isinstance(info, dict) else None
    if isinstance(address, str) and first_run.EMAIL_ADDRESS.fullmatch(address):
        return (f"Share your calendar with {address}: in Google Calendar, open your calendar's "
                "settings, add that address under 'Share with specific people' and choose "
                "'Make changes to events'.")
    return ""


def _calendar_left(saved, left_out):
    """Say which calendar addresses were not saved, from the two numbers alone.

    The page takes too few characters for the store's other limit, so each was too long
    (util/list_pieces.py PIECE_SIZE; a test keeps the number equal).
    """
    one = left_out == 1
    why = f"{'it' if one else 'each'} is longer than 1,000 characters, the most that can be kept."
    if saved:
        return f"{left_out} calendar address{' was' if one else 'es were'} left out: {why}"
    if not left_out:
        words = "No calendar address was found in what you typed."
    elif one:
        words = f"The calendar address you typed could not be saved: {why}"
    else:
        words = f"None of the calendar addresses you typed could be saved: {why}"
    return words + " Anything saved before stays."


def _not_stored(name, problem, calendar):
    """Say that the key store refused a key, or the line of calendar addresses."""
    kind = type(problem).__name__
    if not calendar:
        words = f"One key ({name}) could not be put in Windows' password safe ({kind})."
        if kind == "EarlierLineLostError":
            words += " The one saved before could not be put back whole. Put it in again."
        return words
    # by its name: setup_key_store loads list_pieces.py anew each time, so no class ever matches
    if kind == "EarlierLineLostError":
        return ("Windows' password safe refused your calendar addresses, and the ones saved "
                "before could not be put back whole. Type all of them again.")
    if kind == "NewLinePartlyStoredError":
        return ("Windows' password safe refused your calendar addresses, and it may now hold only "
                "some of them. Type all of them again.")
    return (f"Your calendar addresses could not be put in Windows' password safe ({kind}). "
            "Anything saved before stays.")


def _finder_place(place):
    """Return the page's place in the shape of first_run's city lookup, for the finders."""
    keys = ("name", "region", "country", "country_code", "latitude", "longitude", "timezone")
    return {k: place.get(k) for k in keys}


def _find_extras(cfg, place, notes):
    """Find the city's newspapers and activities page when none are saved; never raises.

    The answers-file run already dropped the old city's when the city changed. Each finder
    that fails or finds nothing is said in one plain note; the save goes on.
    """
    finders = first_run.city_finders
    if finders is None or place.get("latitude") is None or place.get("longitude") is None:
        return
    found, fetch = _finder_place(place), first_run.finder_fetch
    if not first_run.papers_now(cfg):
        try:
            papers = finders.find_newspapers(found, fetch, first_run.NEWSPAPERS_MAX)
        except Exception:  # boundary: no internet or a service that is down
            notes.append("The local newspapers could not be looked up just now, so the news "
                         "card shows your city's own headlines. Run Setup again to look again.")
        else:
            if papers:
                cfg["local_rss"], cfg["local_sources"] = first_run.paper_entries(
                    papers, lambda url: first_run.find_feed(url), lambda *a: None)
                notes.append(finders.describe_newspapers(papers) + ".")
            else:
                notes.append("No local newspapers were found; the news card shows your city's "
                             "own headlines.")
    if not cfg.get("activities_source"):
        try:
            page = finders.find_activities(found, fetch)
        except Exception:  # boundary: no internet or a service that is down
            page = None
        if isinstance(page, dict) and page.get("url"):
            first_run.put_dotted(cfg, "activities_source.url", page["url"])
            first_run.put_dotted(cfg, "activities_source.keywords", page.get("keywords") or [])
            notes.append("Found an activities page for your city: " + str(page["url"]))
        else:
            notes.append("No activities page was found for your city just now.")


def _check_city(folder, choices, clean):
    """Check the choices about films and local news; return (problems, notes, change).

    The cinema's address counts as this Save keeps it, so only when a cinema card is ticked.
    """
    sent = choices.get("city_record") if isinstance(choices, dict) else None
    typed = to_answers(clean).get("cinema_theater_url") if sent else ""
    return city_record.check(folder, sent, typed=typed)


def add_new_keys(config_path, clean, notes=None, city=None, not_saved=None, log=None):
    """Put what the answers-file run skips in the settings file: the page's own choices.

    city: the checked change about films and local news (city_record.check). An emptied position
    box takes both numbers out here: in the answers no number means "keep" (R-STP-52). The
    person's own links follow keep_own; its words go into notes, a fault of it into not_saved,
    and the kind of the fault to `log`.
    """
    notes = notes if notes is not None else []
    cfg = first_run.load_json(config_path, {})
    screens = screens_now(clean.get("screens"), cfg.get("screens"))
    if screens is not None:
        cfg["screens"] = screens
    if clean["place"].get("position_out"):
        for half in ("location.latitude", "location.longitude"):
            first_run.drop_dotted(cfg, half)
    _find_extras(cfg, clean["place"], notes)
    groups = {NODE_GROUP[n] for n in ticked_nodes(clean)}
    cfg["features"] = {g: g in groups for g in first_run.FEATURE_GROUPS}
    cfg["nodes_on"] = ticked_nodes(clean)
    words, fault = keep_own(cfg, clean, log=log)
    notes += words
    if fault and not_saved is not None:
        not_saved.append(fault)
    cfg["calendar_mode"] = clean.get("calendar") or "no"  # the page's calendar tick, for a rerun
    cfg["ai_services"] = list(clean.get("ai_services") or [])  # every AI ticked, for a rerun
    first_run.section_for_usage_cards(cfg)
    # the four everyday-tool ticks: the installed copy turns an unticked tool off (1.0.3, B);
    # nothing saved for a tool (folder, calendar name, number, voice, key) is cleared
    tools = clean.get("tools") or {}
    cfg["tools_on"] = {t: tools.get(t) is True for t in TOOL_IDS}
    plain = [k for k, v in (clean.get("backdrops") or {}).items() if v == "plain"]
    if plain:  # a new file is recorded by the media step once its loop is made
        saved = cfg.get("backdrops") if isinstance(cfg.get("backdrops"), dict) else {}
        cfg["backdrops"] = dict(saved, **{k: {"kind": "plain"} for k in plain})
    apply_titles(cfg, clean)
    apply_node_words(cfg, clean)
    apply_menu_places(cfg, clean)
    region = clean["place"].get("region")
    if region:
        location = cfg.get("location") if isinstance(cfg.get("location"), dict) else {}
        location["region"] = region
        cfg["location"] = location
    city_record.lay_in(cfg, city)
    first_run.write_json(config_path, cfg)


def save(folder, choices, keys, store_secret=None, store_file_secret=None, voice=None,
         key_saved=None, log=None):
    """Check and save the page's choices; store its keys. Returns a dict, never a key.

    {"ok", "saved": key names stored, "missing": key names still needed, "problems", "notes",
    "not_saved": the choices left out, a sentence each, "settings_saved"}. Nothing is saved when
    a choice, a key's name, the screens or the recording is wrong; a choice about films and local
    news that cannot be used is left out, and the rest is saved. "settings_saved" is true once
    the settings are written, also when a step after that fails.
    `store_secret(name, value)` defaults to first_run's own store (looked up when called);
    `store_file_secret(name, text)` to the app's big-secret store. `voice`:
    {"sample_b64", "words"}, saved only when the local voice is picked. `key_saved(name)`
    tells whether a key is already in this copy's store: a saved key is never "missing".
    `log(line)`: where the page server notes a fault, never a key or an address.
    """
    folder = os.path.abspath(folder)
    clean, problems = validate(choices)
    wanted = check_keys(keys, problems)
    recorded = check_voice(voice, clean, problems) if not problems else None
    result = {"ok": False, "saved": [], "missing": [], "problems": problems, "notes": [],
              "not_saved": [], "settings_saved": False}
    sent = {n["key"] for n in process_media.waiting(folder, "upload")}
    if clean.get("assistant_photo") == "new" and not process_media.photo_waiting(folder):
        problems.append("The assistant's photo did not arrive. Pick it again.")
    for key, value in (clean.get("backdrops") or {}).items():
        if value == "new" and key not in sent:
            where = row_name(key, clean["place"].get("name", "")) or OWN_ROW
            problems.append(f"Backdrop for {where}: the photo or video did not arrive. "
                            "Pick it again.")
    wrong, city_left, city = _check_city(folder, choices, clean)
    problems += wrong
    result["not_saved"] += city_left
    if problems:
        return result
    said = []
    fd, answers_path = tempfile.mkstemp(prefix="setup-answers-", suffix=".json")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(to_answers(clean), f, ensure_ascii=False)
        code = first_run.run(folder=folder, answers_file=answers_path, input_fn=_refuse,
                             secret_fn=_refuse, store_secret=lambda n, v: None,
                             print_fn=lambda *a: said.append(" ".join(map(str, a))),
                             assistant_name=clean["assistant_name"])
    except Exception as problem:  # boundary: the save must answer the page, not crash it
        problems.append(f"The settings could not be saved ({type(problem).__name__}).")
        return result
    finally:
        try:
            os.remove(answers_path)
        except OSError:
            pass
    if code != 0:
        problems.extend(line.strip() for line in said if line.strip())
        problems.append("The settings could not be saved.")
        return result
    add_new_keys(personal_path.settings_path(folder), clean, result["notes"], city,
                 result["not_saved"], log)
    result["settings_saved"] = True
    try:  # before the backdrops, whose clean-up drops every upload not kept
        keep_photo(folder, clean.get("assistant_photo"))
    except OSError:
        problems.append("The assistant's photo could not be kept in the app's folder. Pick it "
                        "again in Settings.")
    keep_backdrops(folder, clean.get("backdrops") or {}, clean.get("backdrop_titles") or {})
    try:  # R-INS-88: the icon picture in its own file, never in config.json
        keep_icon(folder, clean.get("app_icon"))
    except OSError:
        problems.append("The icon you picked could not be kept. Pick it again.")
    if recorded:
        try:
            write_voice(folder, *recorded)
        except OSError:
            problems.append("The voice recording could not be saved in the app's folder. "
                            "Put it in voice\\personal-voice as sample.wav, with its words in "
                            "sample.txt, or run Setup again.")
    for name, value in wanted.items():
        calendar = name == "google_calendar_urls" and store_secret is None
        try:
            if name == KEY_FILE_NAME:
                (store_file_secret or keyfile_text_store(folder))(name, value)
                note = _share_note(value)
                if note:
                    result["notes"].append(note)
            elif calendar:
                stored = first_run.store_calendar_links(
                    name, value, lambda *a: None,
                    lambda *counts: result["not_saved"].append(_calendar_left(*counts)))
                if stored is not True:
                    continue  # none of them could be kept: said, and not counted as saved
            else:
                (store_secret or first_run.keyring_store)(name, value)
        except Exception as problem:  # boundary: a store that refuses; the key is never shown
            problems.append(_not_stored(name, problem, calendar))
            continue
        result["saved"].append(name)
    if first_run.HIGHLIGHTLY_KEY in result["saved"]:
        first_run.clear_refused(folder)  # R-VLC-14: a new key lifts a refused mark
        try:
            with open(os.path.join(folder, "data", NEW_SPORTS_KEY_NOTE), "wb"):
                pass
        except OSError:  # boundary: the mark is cleared already; only the late clear is lost
            pass
    held = key_saved or (lambda name: False)
    result["missing"] = [n for n in _needed_keys(clean)
                         if n not in result["saved"] and not held(n)]
    result["ok"] = not problems
    return result
