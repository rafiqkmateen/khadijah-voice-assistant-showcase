r"""Plain first-run setup: asks the install questions one at a time and saves the answers.

Usage: python first_run.py [--answers FILE] [--folder DIR]

Non-secret answers go to DIR/data/config.json (the file the app reads, util/config_loader.py).
Keys are asked for by name, typed once with getpass, and kept in the Windows credential store
under this install's own name (service_name: made from the install folder, the name the
packaged app reads; entries under any other name are never read, copied or deleted). A key is
never written to a file, a log or a command line, and never read from an answers file.
Passwords are never asked for.

The local news questions: a newly typed city is looked up by name (Open-Meteo's free geocoding,
no account or key) and its latitude, longitude, time zone, country and country code are shown
as the answers to keep with Enter or to correct; a failed lookup leaves them blank and says so.
The lookup runs only when a person types a new city, never from an answers file. Each local
newspaper's page is read once to look for its own feed (a feed link in the page's head): with
one it is saved as a "local_rss" entry, without one as a "local_sources" entry read as a page
of headline links. The answer-file keys are the question ids below; "newspapers" is a list of
{"name", "url"} blocks (three at most).

The sports questions (setup 1.0.11): after "Show the sports card", the person's own free
Highlightly key (optional, kept in the credential store), then up to six leagues from the shared
league list (services\sports_leagues.py, sports_module), then one team in each picked league.
NFL, MLB, NBA and NHL teams come from the built-in list (services\sports_teams.json), with no
request; WNBA and soccer teams from the league's current table, read from Highlightly with the
key (league_teams: one counted request, saved in <folder>\data by services\sports_store.py).
Each team is saved in "sports_teams" as {"name", "sport", "league", "id", "abbreviation",
"source": "highlightly"}; a team an earlier setup saved (no "source") is matched by its full name
and kept until it is picked again. A list that cannot be read says why. The tables are read
only when a person types, never from an answers file, where "sports_leagues" is a list of
league keys and "sports_teams" a list of team blocks.

The cinema questions: after "Show cinema showtimes", the cinemas near the city's saved position
are listed from OpenStreetMap's free place search (Nominatim, no account or key) and the person
picks one by number, 'all' for every listed cinema with a web address (five at most), or 'own'
to type a name and web address. A cinema's web address comes from the map data when it has one
(Enter keeps it), else it is asked. Saved as config.json "cinema": {"mode": "single_theater",
"theater_name", "theater_url", "city"} or {"mode": "city", "theaters": [{"name", "url"}],
"city"}, then the optional "coming_soon_url". A new pick drops the old cinema's addresses. A
list that cannot be read stays blank and the setup says so. The list is read only when a person
types, never from an answers file, which uses "cinema_mode", "cinema_name",
"cinema_theater_url", "cinema_theaters" (a list of {"name", "url"} blocks) and
"cinema_coming_soon_url". A typed city also switches the local news card on. The cinema cards
sit in the city's section of the page, so cinema wanted with no city saved asks for the city
first (skippable, and looked up and confirmed like the city question); a skip, or an answers
file with no
city, switches cinema off and says why.

The template questions (CL-314): the clock style is saved as config.json "time_style" ("12",
"24", or "system" for the answer "computer", which follows the Windows clock setting; a skip
keeps "24"); the
words for each screen as
"screen_words": {"laptop": [...], "external": [...]} (answer-file keys "screen_words_laptop"
and "screen_words_external"). The folder of the person's own pictures is no longer asked
(setup 1.0.6, RETIRED_ANSWERS): a folder saved earlier stays in config.json untouched.

The sections (2026-11-25): yes to money_wanted, research_wanted or ai_wanted switches on the
money, market_research or claude group (a group already on stays on); System Applications
(system_wanted) stays on unless the answer is no, which turns it off; when the setup page
wrote a "nodes_on" list, any group switched on here adds its nodes to it. Drone Ops & Editing
(setup 1.0.14, R-INS-77) is three separate choices, mission_planner_wanted, drs_companion_wanted
(its help is DRS Companion's notice, R-INS-78) and premiere_wanted (_drone_nodes): any yes
switches the "video" group on, three noes (or no answer while it was off) leave it off; each
yes adds its node to "nodes_on" and each no takes it out, and a typed install with a yes writes
"nodes_on" (every node of every group that is on, plus the yes nodes), so DRS Companion is
fetched only once its notice was shown. An older answers file's "drone_wanted" is read and left
unused (RETIRED_ANSWERS).
The Webull app key and secret are asked only after a yes to money_wanted. "ai_service" (claude,
gemini, chatgpt, grok, deepseek or muse) is asked only when a key of an AI other than Claude was
typed in this run; an answers file may give it.

Every question can be skipped, the newspaper names and web addresses included.

The rest of Setup sits beside this file, one file for each job: setup_basics (shared helpers),
setup_web (the one web read), setup_key_store (the key store and its keys), setup_questions (the
question table), setup_answers (check, ask, the answers file), setup_screens, setup_cinemas,
setup_sports_lists, setup_sports_ask, setup_sports_fetch, setup_city_lookup and
setup_city_place. They never import this file, so it is the one place that runs (run, main).
This file holds what a stand-in must reach: the screen reader and the city finders, the page's
choices module, and the cards the answers switch on. The public names the settings page reads
(check, QUESTIONS, SERVICE_NAME, teams_answer ...) are imported here and read as first_run.NAME.
"""

import argparse
import getpass
import os
import sys

import personal_path  # util\personal.py: where the settings file and the key store are
import setup_screens  # name_found_screens below holds the screen reader
from setup_answers import (  # noqa: F401
    ask_one,
    ask_paper,
    ask_papers,
    ask_voice_files,
    check,
    check_papers,
    read_answers,
)
from setup_basics import (  # noqa: F401  (read as first_run.NAME by the page and the tests)
    NO,
    YES,
    BadAnswer,
    drop_dotted,
    finite_number,
    get_dotted,
    load_json,
    no_hidden,
    on_globe,
    plain_value,
    print_list,
    put_dotted,
    tasks_file,
    typed_plain,
    web_address,
    write_json,
)
from setup_cinemas import (  # noqa: F401
    CINEMAS_LISTED,
    CINEMAS_MAX,
    NO_CITY_CINEMA_NOTE,
    NOMINATIM_URL,
    OSM_CREDIT,
    ask_cinema,
    check_cinemas,
    cinema_named,
    finish_cinema,
    listed_cinemas,
    lookup_cinemas,
    save_cinema,
)
from setup_city_lookup import (  # noqa: F401
    GEOCODE_URL,
    NEWSPAPER_LIMIT,
    NEWSPAPERS_MAX,
    find_feed,
    links_pattern,
    lookup_city,
    paper_entries,
    papers_now,
)
from setup_city_place import (  # noqa: F401
    agree_city,
    city_changed,
    city_for_cinema,
    city_key,
    forget_old_extras,
    is_saved_city,
    look_up_city,
    position_now,
    position_saved,
    saved_city,
    saved_place,
    settle_place,
)
from setup_key_store import (  # noqa: F401
    EMAIL_ADDRESS,
    KEY_STORE_MARKER,
    LINKS_PIECES_MAX,
    SERVICE_NAME,
    STORE_PREFIX,
    calendar_links_counter,
    calendar_share_note,
    earlier_keys_notice,
    keyfile_store,
    keyring_store,
    mark_key_store,
    secret_reader_for,
    secret_saved,
    secret_saved_for,
    service_name,
    store_calendar_links,
    store_of,
)
from setup_questions import (  # noqa: F401
    DRONE_GROUP,
    DRONE_QUESTIONS,
    FEATURE_GROUPS,
    QUESTIONS,
    RETIRED_ANSWERS,
    RETIRED_GROUPS,
    SECRET_IDS,
    SECTIONS,
    TOOL_QUESTIONS,
    WANTED_GROUPS,
)
from setup_screens import (  # noqa: F401
    SCREEN_INCHES,
    SCREEN_PARTS,
    SCREEN_PX,
    SCREEN_SCALE,
    check_screens,
    match_saved_screen,
    screen_entry,
    screen_key,
)
from setup_sports_ask import ask_teams, match_team  # noqa: F401
from setup_sports_fetch import clear_refused, league_teams, sports_store  # noqa: F401
from setup_sports_lists import (  # noqa: F401
    HIGHLIGHTLY_KEY,
    LEAGUE_BY_KEY,
    LEAGUES_MAX,
    SPORTS_LEAGUES,
    TEAM_PROBLEMS,
    TEAMS_MAX,
    league_of,
    leagues_within_limit,
    sports_module,
    teams_answer,
    unsaved_old_team,
)
from setup_web import FETCH_TIMEOUT, USER_AGENT, finder_fetch  # noqa: F401

try:  # the two finders sit beside this file in the package
    import city_finders
    import screen_detect
except ImportError:  # imported from a folder without them: the typed questions stay
    city_finders = screen_detect = None

PROJECT_ROOT = os.getcwd()  # the install folder; pass --folder to name it outright
# This copy sits in <Khadijah's folder>\settings_page\helpers (the installer's own sits two
# folders deep as well), so its folder is two up; the key store name (setup_key_store) depends on
# it. A copy run from your tools folder is told the program folder instead
# (ASSISTANT_PROJECT_ROOT).
INSTALL_FOLDER = personal_path.PROGRAM_ROOT
TASKS_FOLDER = "user-tasks"  # the to-do list's folder inside the app's folder, when skipped


def ask(q, default, input_fn=input, print_fn=print):
    """Ask one question until the answer fits (setup_answers.ask_one), with the screen reader.

    The screen reader is the `screen_detect` this file holds, looked up at each call, so a
    stand-in put on first_run.screen_detect is the one used.
    """
    return ask_one(q, default, input_fn, print_fn, finder=screen_detect)


def name_found_screens(found, default, input_fn, print_fn):
    """Name the screens Windows reported (setup_screens.name_found_screens), with the reader.

    The reader is the `screen_detect` this file holds, looked up at each call.
    """
    return setup_screens.name_found_screens(found, default, input_fn, print_fn,
                                            finder=screen_detect)


def _find_local_extras(cfg, found, feed_fn, set_items, print_fn, fetch=None):
    """Find the agreed city's newspapers and an activities page; nothing is asked or lost.

    Only what is not set yet is filled in, and a failed search leaves the card on the city's
    own headlines (no internet, nothing found, a service that is down).
    """
    if city_finders is None:
        return
    fetch = fetch or finder_fetch
    if not papers_now(cfg):
        print_fn("\nLooking for your city's local newspapers (this can take up to two "
                 "minutes)...")
        papers = city_finders.find_newspapers(found, fetch, NEWSPAPERS_MAX)
        if papers:
            cfg["local_rss"], cfg["local_sources"] = paper_entries(papers, feed_fn, print_fn)
            print_fn(city_finders.describe_newspapers(papers))
            set_items.append("Local newspapers: " + ", ".join(p["name"] for p in papers))
        else:
            print_fn("No local newspapers were found; the news card shows your city's own "
                     "headlines.")
    if not cfg.get("activities_source"):
        print_fn("\nLooking for an activities page for your city...")
        page = city_finders.find_activities(found, fetch)
        if page:
            put_dotted(cfg, "activities_source.url", page["url"])
            put_dotted(cfg, "activities_source.keywords", page["keywords"])
            print_fn("Found an activities page for your city.")
            set_items.append("Activities page: " + page["url"])
        else:
            print_fn("No activities page was found for your city.")


def _features(cfg, answers, stored):
    """Switch on the cards for what was given; a group already on stays on."""
    old = cfg.get("features") if isinstance(cfg.get("features"), dict) else {}
    earned = {
        # needs no account: on unless a no, or a skip while it was turned off before
        "system": answers.get("system_wanted") is True or (
            answers.get("system_wanted") is None and old.get("system") is not False),
        "google": answers.get("google_wanted") is True,  # its own tick, never a calendar answer
        "sports": answers.get("sports_wanted") is True,
        "cinema": answers.get("cinema_wanted") is True,
        # the package's local news card reads the person's own city (city_digest.py)
        "local_digest": bool(answers.get("city")),
    }
    for qid, group in WANTED_GROUPS.items():
        earned[group] = answers.get(qid) is True
    cfg["nodes"] = True
    cfg["template"] = True  # the home page is the personal assistant template
    cfg["features"] = {g: old.get(g) is True or earned.get(g, False) for g in FEATURE_GROUPS}
    for group in RETIRED_GROUPS:  # an older config's group with no section in the package
        cfg["features"][group] = False
    if answers.get("cinema_off"):  # cinema was wanted but no city was given (city_for_cinema)
        cfg["features"]["cinema"] = False
    if answers.get("system_wanted") is False:  # the one section a typed no turns off again
        cfg["features"]["system"] = False


def _tools_guess(cfg, ask_store):
    """Return the four tool ticks a copy saved before 1.0.3 had in use (saved_progress's guess).

    `ask_store`: the calendar's secret address may be looked for in the real store by name (a
    typed run on the real store only; a test's stand-in is never compared with it).
    """
    calendar = bool(str(cfg.get("google_calendar_id") or "").strip()) or cfg.get(
        "calendar_mode") in ("read", "add")
    if not calendar and ask_store and cfg.get("calendar_mode") != "no":
        calendar = bool(secret_saved("google_calendar_urls"))
    return {"calendar": calendar,
            "tasks": bool(str(cfg.get("obsidian_inbox_path") or "").strip()),
            "whatsapp": cfg.get("whatsapp_enabled") is True,
            "voice": bool(str(cfg.get("voice_engine") or "").strip())}


PAGE_CHOICES = None  # the page's choices module, set by it when it loads (one copy of it)


def load_page_choices():
    """Return the page's choices module: the one that loaded this file, else setup_page's."""
    if PAGE_CHOICES is not None:
        return PAGE_CHOICES
    from setup_page import choices  # beside this file; imported here, as it imports us
    return choices


def group_node_ids(group):
    """Return the setup page's node ids of one features.py group, in menu order, or []."""
    try:
        choices = load_page_choices()  # imported here, as the page imports us
    except ImportError:
        return []
    return [n["id"] for s in choices.SECTIONS for n in s["nodes"] if n["group"] == group]


def listed_nodes(feats, left_out=None):
    """Return every node of the groups that are on, for a config that had no node list."""
    return [n for g in FEATURE_GROUPS if g != left_out and feats.get(g) is True
            for n in group_node_ids(g)]


def _add_group_nodes(cfg, old_features):
    """Add a newly switched-on group's nodes to a node list the setup page wrote.

    For every group this run switched on (_features: off before, on now, so cinema switched
    off for want of a city adds nothing), and only when config.json already has "nodes_on":
    a group already on keeps the nodes the person picked, and a config without the list gets
    none (every node of a group on shows).
    """
    nodes = cfg.get("nodes_on")
    if not isinstance(nodes, list):
        return
    now = cfg.get("features") if isinstance(cfg.get("features"), dict) else {}
    for group in FEATURE_GROUPS:
        if group == DRONE_GROUP:  # its nodes go by their own questions (_drone_nodes)
            continue
        if now.get(group) is not True or old_features.get(group) is True:
            continue
        for node in group_node_ids(group):
            if node not in nodes:
                nodes.append(node)


def _drone_nodes(cfg, answers, old_features):
    """Apply the three Drone Ops & Editing answers to the "video" group and to "nodes_on".

    Any yes switches the group on; three noes, or no answer while it was off, leave it off; a
    group already on with no answer stays on. A node list the page wrote gains each yes node and
    loses each no node. With no node list (a typed install), a yes, or a no while the group stays
    on, writes one: every node of every other group that is on, the drone nodes an older copy
    showed (the group on before, less each no, and never DRS Companion: it downloads, so only a
    typed yes adds it), and each yes node.
    """
    said = {qid: answers.get(qid) for qid in DRONE_QUESTIONS}
    yes = [DRONE_QUESTIONS[q] for q, v in said.items() if v is True]
    no = [DRONE_QUESTIONS[q] for q, v in said.items() if v is False]
    feats = cfg["features"]
    was_on = old_features.get(DRONE_GROUP) is True
    if yes:
        feats[DRONE_GROUP] = True
    elif len(no) == len(DRONE_QUESTIONS) or not was_on:
        feats[DRONE_GROUP] = False
    nodes = cfg.get("nodes_on")
    if isinstance(nodes, list):
        nodes[:] = [n for n in nodes if n not in no] + [n for n in yes if n not in nodes]
        return
    if not yes and not (no and feats[DRONE_GROUP]):
        return
    out = listed_nodes(feats, DRONE_GROUP)
    if was_on and feats[DRONE_GROUP]:
        out += [n for n in group_node_ids(DRONE_GROUP)
                if n not in no and n != DRONE_QUESTIONS["drs_companion_wanted"]]
    cfg["nodes_on"] = out + [n for n in yes if n not in out]


def section_for_usage_cards(cfg, keys_held=()):
    """Switch the AI section on for an AI with no item to tick (R-INS-87).

    The app draws ChatGPT's, Grok's, DeepSeek's and Muse's usage cards by their saved key, in
    that section. One of them picked, or its key held in a typed run, is enough. With no node
    list every node of a group on shows, so one is written first and Claude Usage and Gemini
    Usage do not come with it, nor DRS Companion, which Setup fetches when the list names it.
    """
    choices = load_page_choices()  # imported here, as the page imports us

    own = {ai: key for ai, key in choices.AI_KEY_NAMES.items()
           if ai not in choices.USAGE_NODES.values()}
    feats = cfg.get("features")
    saved = cfg.get("ai_services")
    picked = [cfg.get("ai_service")] + (saved if isinstance(saved, list) else [])
    if not isinstance(feats, dict) or feats.get("claude") is True:
        return
    if not (any(ai in picked for ai in own) or set(own.values()) & set(keys_held)):
        return
    if not isinstance(cfg.get("nodes_on"), list):
        cfg["nodes_on"] = [n for n in listed_nodes(feats)
                           if n != DRONE_QUESTIONS["drs_companion_wanted"]]
    feats["claude"] = True


def _page_suggestions(folder):
    """Return the setup page's unfinished choices as suggestions (R-INS-57), or None."""
    try:
        choices = load_page_choices()  # imported here, as the page imports us
    except ImportError:
        return None
    try:
        return choices.typed_defaults(folder)
    except Exception:  # boundary: a bad progress file must never stop the questions
        return None


PAGE_NOTE = ("\nThe setup page was closed, so the questions are asked here. The answers you chose "
             "on the setup page are suggested in square brackets: press Enter to keep each one. "
             "Keys are never kept by the page, so type them again.")
PAGE_LOST = "\nWhat you chose on the setup page could not be used, so everything is asked here."


def run(folder=PROJECT_ROOT, answers_file=None, input_fn=input, secret_fn=getpass.getpass,
        store_secret=keyring_store, print_fn=print, store_file_secret=None,
        assistant_name=None, lookup_fn=None, feed_fn=None, teams_fn=None, cinemas_fn=None,
        page_choices=False):
    """Ask (or read) every answer, save the non-secret ones, store keys; return the exit code.

    `assistant_name`: the name Setup already asked first (it names the install folder), so it is
    saved and never asked again. `lookup_fn(city)`, `feed_fn(url)` and `cinemas_fn(lat, lon)`
    find a city's place, a newspaper's feed and the cinemas near a place (default: lookup_city,
    find_feed and lookup_cinemas; tests give stand-ins). A league's teams come from
    league_teams with the Highlightly key typed in this run, else the one saved in `folder`'s
    own store (read only on the real store); `teams_fn(sport, league)`, when given, lists
    every league instead (tests). `page_choices` (install.ps1's --from-page: the setup page
    ran and did not save): a typed run suggests the page's choices from its saved progress and
    carries what no question asks; the used progress is removed after the save (R-INS-57).
    """
    input_fn = typed_plain(input_fn)  # no typed line keeps a hidden direction character
    lookup_fn = lookup_fn or lookup_city
    feed_fn = feed_fn or find_feed
    cinemas_fn = cinemas_fn or lookup_cinemas
    folder = os.path.abspath(folder)
    sports_key = {"typed": ""}  # the Highlightly key typed in this run, held in memory only

    def list_teams(key):
        """One league's team list for the typed questions (league_teams' answer)."""
        lg = LEAGUE_BY_KEY[key]
        if teams_fn is not None:
            try:
                found = list(teams_fn(lg["sport"], lg["league"]) or [])
            except Exception:  # boundary: a lister that fails must not stop the setup
                return teams_answer(key, why="unreadable")
            return teams_answer(key, found, "" if found else "empty")
        api_key = sports_key["typed"]
        if not api_key and not lg.get("builtin") and store_secret is keyring_store:
            api_key = secret_reader_for(folder)(HIGHLIGHTLY_KEY) or ""
        try:
            return league_teams(key, typed_key=api_key, folder=folder)
        except Exception:  # boundary: a list that fails must not stop the setup
            return teams_answer(key, why="unreadable")

    earlier = earlier_keys_notice(folder)  # said once, before any question
    if earlier:
        print_fn(earlier)
    if store_file_secret is None:
        def store_file_secret(name, path):
            keyfile_store(name, path, folder)
    data_dir = os.path.join(folder, "data")
    config_path = personal_path.settings_path(folder)
    file_answers = None
    if answers_file:
        file_answers, problem = read_answers(answers_file)
        if problem:
            print_fn(problem)
            return 2
    example = load_json(os.path.join(data_dir, "config.example.json"), {})
    try:
        cfg = load_json(config_path, example)
    except ValueError:
        print_fn("The existing settings file cannot be read; fix or move it, then run again.")
        return 1
    for target in ("location.latitude", "location.longitude"):
        saved = get_dotted(cfg, target)
        if isinstance(saved, (int, float)) and finite_number(saved) is None:
            drop_dotted(cfg, target)  # NaN or 1e999 is no position: not set, not saved again
    if file_answers is not None and file_answers.get("sports_teams") is not None:
        # R-VLC-19: a team without the mark may come back only when an earlier setup saved it
        old = unsaved_old_team(file_answers["sports_teams"], cfg.get("sports_teams"))
        if old is not None:
            print_fn(f"Answer to 'sports_teams': {old['name']} has no mark of a team picked "
                     "from Setup's lists and was not saved before; pick it again from the "
                     "lists.")
            return 2
    if (file_answers is None and os.path.isfile(config_path)
            and not isinstance(cfg.get("tools_on"), dict)):
        # saved before the ticks were kept (1.0.2): what was in use is each question's default
        cfg["tools_on"] = _tools_guess(cfg, store_secret is keyring_store)
    page = _page_suggestions(folder) if page_choices and file_answers is None else None
    if page:
        print_fn(PAGE_NOTE)
    elif (page_choices and file_answers is None
            and os.path.isfile(os.path.join(data_dir, "setup-progress.json"))):
        print_fn(PAGE_LOST)  # R-STP-50: said once, before the first question
    page_words = []
    set_items, skipped, missing_keys = [], [], []
    share_note = None  # whom to share the calendar with, shown last so it is not scrolled away
    answers, stored, held = {}, set(), set()  # held: keys saved before this run
    found = None  # what the city lookup found, when a new city was typed
    city_agreed = False  # the person said the found city is theirs: its place is not asked
    city_kept = False  # the typed city is the saved one and its place is saved: not asked
    old_city = saved_city(cfg)  # the city saved before this run, to tell a change (R-INS-25)
    old_pos = ((get_dotted(cfg, "location.latitude"), get_dotted(cfg, "location.longitude"))
               if position_saved(cfg) else None)
    before = (old_city, old_pos, {q["target"]: get_dotted(cfg, q["target"])
                                  for q in QUESTIONS if q.get("found")})
    from_file = file_answers is not None
    city_unconfirmed = False  # a typed city was looked up but not found, failed or refused
    unset_place = []  # place values left unset this run: removed only when the city changed
    changed = None  # settled right after the place questions, before the cinema list uses it
    passed_place = False
    section = None
    for q in QUESTIONS:
        if passed_place and changed is None and not q.get("found"):
            changed = settle_place(cfg, answers, before, unset_place, city_agreed, from_file,
                                    print_fn, city_unconfirmed)
        passed_place = passed_place or bool(q.get("found"))
        if q.get("when") and answers.get(q["when"]) is not True:
            continue
        if (q.get("typed_when") and file_answers is None
                and answers.get(q["typed_when"]) is not True):
            continue  # the person did not say yes, so nothing more is asked about it
        after = q.get("after_key")
        if after and file_answers is None and not set(
                [after] if isinstance(after, str) else after) & stored:
            continue  # asked only after one of those keys was typed in this run
        if q.get("advanced") and file_answers is None:
            continue  # only an answers file can set an advanced item; a person is never asked
        if q.get("typed_only") and file_answers is not None:
            continue  # chosen from a live list by typing; the file uses the advanced items
        # the voice the app will use: this run's answer, else the saved one, else the app's
        # own default, the local voice (settings.py), so a skipped Voice question still asks
        # for the files the local voice needs
        voice_now = str(get_dotted(cfg, "voice_engine") or "omni").strip().lower()
        backup = file_answers is None and q.get("backup_for") == voice_now
        if backup and q["kind"] != "secret" and "elevenlabs_api_key" not in stored:
            continue  # the backup's voice id is asked only after its key was typed
        if backup:
            q = dict(q, prompt=q["backup_prompt"], why=q["backup_why"])
        elif q.get("voice_is") and voice_now != q["voice_is"]:
            if file_answers is None or q["kind"] == "secret":
                continue  # another voice was picked, so nothing is asked or missing for this
        if q["section"] != section and file_answers is None:
            section = q["section"]
            print_fn(f"\n== {section} ==")
        if q["kind"] == "voicefile":
            if q["id"] == "voice_sample":  # asks for both files; voice_words is asked there
                words_q = next(w for w in QUESTIONS if w["id"] == "voice_words")
                got = ask_voice_files(q, words_q, folder, input_fn, print_fn)
                if got:
                    set_items.append(f"Voice recording and its words: {got}")
                else:
                    skipped.append("Voice recording and its words (the local voice is silent)")
            continue
        if q["kind"] == "secret":
            value = None
            # read only for a typed run on the real store's own function, so a test's stand-in
            # store is never compared with the real Windows credential store
            saved = (file_answers is None and store_secret is keyring_store
                     and secret_saved(q["id"]))
            if file_answers is None:
                print_fn(f"\n{q['why']}")
                how = "Enter keeps the one already saved, or skip" if saved else "or skip"
                typed = secret_fn(f"{q['prompt']} (typed, not shown; {how}): ").strip()
                value = None if typed.lower() in ("", "skip") else typed
            kept = False
            if value and q["id"] == "google_calendar_urls" and store_secret is keyring_store:
                kept = store_calendar_links(q["id"], value, print_fn)
            elif value:
                store_secret(q["id"], value)
                kept = True
            if value and q["id"] == HIGHLIGHTLY_KEY:
                sports_key["typed"] = value  # this run's team lists use it (R-VLC-14)
                if kept:
                    clear_refused(folder)  # a new key: a refused mark no longer holds
            if kept:
                stored.add(q["id"])
                set_items.append(q["prompt"] + " (stored in the credential store)")
            elif saved:
                held.add(q["id"])
                set_items.append(q["prompt"] + " (already saved)")
            elif not backup and not q.get("never_missing"):  # optional keys are never missing
                missing_keys.append(q["prompt"])  # in words, not the code name
            continue
        old = get_dotted(cfg, q["target"]) if q["target"] else None
        if q["kind"] == "papers":
            old = papers_now(cfg) or None
        if q.get("found") and found is not None and (city_agreed or not old_city):
            old = found.get(q["found"]) or None  # a new city: its own place, or nothing
        # a typed city not found or not agreed: the saved values are the defaults (R-INS-25)
        if (q.get("found") not in (None, "latitude", "longitude") and file_answers is None
                and not city_agreed and not city_kept
                and city_changed(old_city, old_pos, answers.get("city"),
                                  position_now(cfg, unset_place))):
            old = None  # the position typed proves a new city: the old one's are no default
        # R-INS-57: the page's answer is the suggestion (Enter keeps it); its place values only
        # for the page's own city. `old` stays the saved one for the city logic.
        offer = old
        if page and q["id"] in page["answers"] and (
                not q.get("found") or city_key(answers.get("city")) == city_key(page["city"])):
            offer = page["answers"][q["id"]]
        if q["id"] == "assistant_name" and assistant_name:
            value = assistant_name
        elif file_answers is not None:
            value = file_answers.get(q["id"])
        elif city_agreed and q.get("found") and found.get(q["found"]) not in (None, ""):
            value = found[q["found"]]  # agreed city: its own place, country and time zone
        elif city_kept and q.get("found") and old not in (None, ""):
            value = old  # the same city as saved: its saved place, country and time zone stay
        elif q["kind"] == "teams":
            value = ask_teams(q, offer, answers.get("sports_leagues"), list_teams, input_fn,
                               print_fn)
            leagues_within_limit(cfg, answers, value)
        elif q["kind"] == "cinema":
            has_key = "anthropic_api_key" in stored or bool(
                str(cfg.get("anthropic_api_key") or "").strip())
            page_cinema = page["cinema"] if page else None  # the page's cinema, if it chose one
            value, new = ask_cinema(q, page_cinema or cfg.get("cinema"), cfg, cinemas_fn,
                                     input_fn, print_fn, has_key)
            if value is None:
                skipped.append(q["prompt"])
                continue
            if new or (page_cinema and value is page_cinema):
                save_cinema(cfg, value)
            answers["cinema_chosen"] = True
            set_items.append(f"{q['prompt']}: {cinema_named(cfg['cinema'])}")
            continue
        else:
            value = ask(q, offer, input_fn, print_fn)
        if q.get("lookup") and file_answers is None and value is None and old:
            value = old  # "skip" keeps the saved city, as Enter does (R-INS-22)
        if q.get("lookup") and file_answers is None and value:
            value = " ".join(str(value).split())
            same = is_saved_city(value, old, cfg)  # case, spaces, accents aside
            city_agreed = False
            city_kept = same and position_saved(cfg)  # the saved place stays, nothing asked
            if city_kept:
                if city_key(value) != city_key(old):
                    value = old  # "City, Country" typed again: saved as the city's own name
            else:
                found = look_up_city(lookup_fn, value, print_fn)
                if found:
                    value, found, city_agreed = agree_city(q, value, found, lookup_fn,
                                                            input_fn, print_fn)
                    if value is None and old:  # refused, nothing typed: the saved city stays
                        value, found, city_kept = old, None, position_saved(cfg)
                    elif (not city_agreed and not found and position_saved(cfg)
                          and is_saved_city(value, old, cfg)):
                        found, city_kept = None, True  # the saved city again, not found now
                        if city_key(value) != city_key(old):
                            value = old  # "City, Country": saved as the city's own name
                elif city_key(value) == city_key(old):  # not found now: saved answers stay
                    found, city_kept = None, True
                city_unconfirmed = not city_agreed  # looked up, but no agreed place
        if q["id"] == "obsidian_inbox_path" and value is None and not old:
            value = os.path.join(folder, TASKS_FOLDER)  # never tasks switched off by a skip
            os.makedirs(value, exist_ok=True)
            answers[q["id"]] = value
            put_dotted(cfg, q["target"], value)
            set_items.append(f"{q['prompt']}: the {TASKS_FOLDER} folder inside the app's folder")
            continue
        if value is None:
            if q.get("found") and q["target"]:
                unset_place.append(q["target"])  # removed at the end only if the city changed
            if not q.get("advanced"):  # a hidden question was never asked, so it was not skipped
                skipped.append(q["prompt"])
            continue
        answers[q["id"]] = value
        if q["id"] == "cinema_wanted" and value is True:
            has_city, cinema_found, agreed = city_for_cinema(
                cfg, answers, file_answers is None, lookup_fn, input_fn, print_fn)
            if agreed:  # a city typed here and agreed is searched for like the city question
                found, city_agreed = cinema_found, True
            if not has_city:
                answers["cinema_wanted"] = False  # its own questions are not asked
                answers["cinema_off"] = True
                skipped.append(f"{q['prompt']} (no city)")
                continue
        if q["kind"] == "papers":
            if value != old:
                rss, pages = paper_entries(value, feed_fn, print_fn)
                cfg["local_rss"], cfg["local_sources"] = rss, pages
            set_items.append(f"{q['prompt']}: {plain_value(q, value) or 'none'}")
            continue
        if q["kind"] == "keyfile":
            store_file_secret(q["store_as"], value)
            stored.add(q["store_as"])
            set_items.append(q["prompt"] + " (its text stored in the credential store)")
            if q["store_as"] == "google_service_account":
                share_note = calendar_share_note(value)
            continue
        if q["target"]:
            put_dotted(cfg, q["target"], value)
        if q["target"] in ("cinema.mode", "cinema.theater_name", "cinema.theater_url",
                           "cinema.theaters"):
            answers["cinema_chosen"] = True  # an answers file named the cinema
        set_items.append(f"{q['prompt']}: {plain_value(q, value)}")
    if changed is None:
        changed = settle_place(cfg, answers, before, unset_place, city_agreed, from_file,
                                print_fn, city_unconfirmed)
    if changed:  # the old city's newspapers and activities page would be wrong
        forget_old_extras(cfg, answers)
    if city_agreed and file_answers is None:
        _find_local_extras(cfg, found, feed_fn, set_items, print_fn)
    elif city_kept and not changed and file_answers is None and position_saved(cfg):
        if city_finders is not None and not (papers_now(cfg) and cfg.get("activities_source")):
            place = saved_place(cfg, lookup_fn)  # looked up again only right before a search
            _find_local_extras(cfg, place, feed_fn, set_items, print_fn)
    finish_cinema(cfg, answers)
    old_features = cfg.get("features") if isinstance(cfg.get("features"), dict) else {}
    _features(cfg, answers, stored)
    if answers.get("ai_wanted") is True and not set(group_node_ids("claude")) & set(
            cfg.get("nodes_on") or []):  # on only for the other AIs: a yes adds its items
        old_features = dict(old_features, claude=False)
    _add_group_nodes(cfg, old_features)
    _drone_nodes(cfg, answers, old_features)
    if page:  # what no typed question asks, as the page would have saved it (R-INS-57)
        choices = load_page_choices()  # imported here, as the page imports us
        page_words = choices.apply_page_picks(cfg, page, answers)
    if answers.get("ai_wanted") is not False:  # a typed no to the AI section stands
        section_for_usage_cards(cfg, stored | held)
    # A typed run saves the four ticks, as the page does (R-INS-37), and so does an answers file
    # that names a tool question (a fresh silent install's); the page's own run never does.
    if file_answers is None or set(file_answers) & set(TOOL_QUESTIONS):
        ticks = cfg.get("tools_on") if isinstance(cfg.get("tools_on"), dict) else {}
        cfg["tools_on"] = {"calendar": ticks.get("calendar") is True,
                           "tasks": ticks.get("tasks") is True,
                           "whatsapp": cfg.get("whatsapp_enabled") is True,
                           "voice": ticks.get("voice") is True}
    write_json(config_path, cfg)
    if page:  # the files sent to the page are kept for the media step; its progress is used up
        choices.keep_page_backdrops(folder, page)
        try:
            os.remove(os.path.join(data_dir, "setup-progress.json"))
        except OSError:
            pass
    mark_key_store(folder)
    tasks_file(get_dotted(cfg, "obsidian_inbox_path"))
    print_fn("\nSetup finished.")
    print_list(print_fn, "Set", set_items)
    print_list(print_fn, "Skipped", skipped)
    if page_words:  # R-STP-49, R-STP-50: what was left or not kept of the page's choices
        print_list(print_fn, "Your own links and the setup page", page_words)
    if missing_keys:
        print_list(print_fn, "Keys still missing (run setup again to type them)", missing_keys)
    if share_note:
        print_fn(share_note)
    return 0


def main(argv=None):
    """Command-line entry point."""
    parser = argparse.ArgumentParser(description="First-run setup questions.")
    parser.add_argument("--answers", help="JSON file of non-secret answers (unattended)")
    parser.add_argument("--folder", default=None,
                        help="install folder (default: the current folder)")
    parser.add_argument("--assistant-name", default=None,
                        help="the assistant's name, already asked by Setup (not asked again)")
    parser.add_argument("--from-page", action="store_true",
                        help="the setup page ran and did not save: suggest its choices")
    args = parser.parse_args(argv)
    return run(folder=args.folder or os.getcwd(), answers_file=args.answers,
               assistant_name=(args.assistant_name or "").strip() or None,
               page_choices=args.from_page)


if __name__ == "__main__":
    sys.exit(main())
