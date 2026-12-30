"""The shared league list, and the checks of saved leagues and teams (R-VLC-07, R-VLC-19).

sports_module loads one of the files the sports card shares with setup (sports_leagues.py
or sports_store.py in the services folder) once a process. It imports no other part of Setup
but the basics.
"""

import importlib.util
import os
import re
import threading

import personal_path  # util\personal.py: the program folder
from setup_basics import BadAnswer, no_hidden, put_dotted

# R-VLC-07 (setup 1.0.11, the owner's rule): one team in each league, six leagues at most
TEAMS_MAX = 6
LEAGUES_MAX = 6
HIGHLIGHTLY_KEY = "highlightly_api_key"  # the sports key's name in the credential store
HIGHLIGHTLY_TIMEOUT = 12  # seconds for one Highlightly request
SPORTS_FILES = ("sports_leagues", "sports_store")
_sports_modules = {}
_sports_lock = threading.Lock()


def sports_module(name):
    r"""Load one of the files the sports card shares with setup (setup 1.0.11), once a process.

    `<this folder>\..\..\services\<name>.py` comes first (the unzipped package before the
    install, the install after, Setup's temporary folder; for this copy, Khadijah's own
    services), else `<this folder>\vanilla\services\<name>.py`. Loaded by file path as
    `pa_<name>`, so Assistant's own services package is never imported or changed. Raises
    ImportError when neither copy is there.
    """
    if name not in SPORTS_FILES:
        raise ImportError(f"{name} is not a shared sports file")
    with _sports_lock:
        if name in _sports_modules:
            return _sports_modules[name]
        here = os.path.dirname(os.path.abspath(__file__))
        # the program's own services folder is looked in first
        places = (os.path.join(personal_path.PROGRAM_ROOT, "services"),
                  os.path.join(here, "vanilla", "services"))
        path = next((os.path.join(p, name + ".py") for p in places
                     if os.path.isfile(os.path.join(p, name + ".py"))), None)
        if path is None:
            raise ImportError(f"{name}.py is missing")
        spec = importlib.util.spec_from_file_location("pa_" + name, path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        _sports_modules[name] = module
        return module


def _league_list():
    """Return the shared league list (key, sport, league, name, builtin, ...); [] if missing."""
    try:
        return [dict(lg) for lg in sports_module("sports_leagues").LEAGUES]
    except (ImportError, OSError, SyntaxError, AttributeError):  # boundary: a missing file
        return []  # costs only the sports questions, never the rest of the setup


# The leagues offered: `key`, `sport`, `league` and `name` are the words saved teams carry
SPORTS_LEAGUES = _league_list()


LEAGUE_BY_KEY = {lg["key"]: lg for lg in SPORTS_LEAGUES}
LEAGUE_BY_PAIR = {(lg["sport"], lg["league"]): lg for lg in SPORTS_LEAGUES}
_LEAGUE_PAIRS = set(LEAGUE_BY_PAIR)
SOURCE_MARK = ("source", "highlightly")  # the mark a team saved by setup 1.0.11 or later carries


def check_leagues(raw):
    """League keys from numbers in SPORTS_LEAGUES or their keys, six at most (R-VLC-07)."""
    parts = raw if isinstance(raw, list) else str(raw).split(",")
    out = []
    for part in parts:
        word = str(part).strip().lower()
        if not word:
            continue
        if word.isdigit() and 1 <= int(word) <= len(SPORTS_LEAGUES):
            word = SPORTS_LEAGUES[int(word) - 1]["key"]
        if word not in LEAGUE_BY_KEY:
            raise BadAnswer("Please pick leagues from the list, by number or name.")
        if word not in out:
            out.append(word)
    if len(out) > LEAGUES_MAX:
        raise BadAnswer(f"Please pick {LEAGUES_MAX} leagues at most.")
    return out or None


def league_of(team):
    """Return the league list's entry a saved team's sport and league words point to, or None."""
    if not isinstance(team, dict):
        return None
    return LEAGUE_BY_PAIR.get((team.get("sport"), team.get("league")))


def league_name(team):
    """Return a saved team's league in words, also for a league no longer on the list."""
    lg = league_of(team)
    if lg:
        return lg["name"]
    return "a league no longer on the list"


def is_new_team(team):
    """Tell whether a saved team carries the mark (R-VLC-19); never judged by its id."""
    return isinstance(team, dict) and team.get(SOURCE_MARK[0]) == SOURCE_MARK[1]


def _builtin_team(key, team_id):
    """Return one team of a league's built-in list by id, or None."""
    try:
        return sports_module("sports_leagues").builtin_team(key, team_id)
    except (ImportError, OSError, SyntaxError, AttributeError):  # boundary: a missing file
        return None


def check_teams(raw):
    """Return teams in the saved shape, one a league and six leagues at most (R-VLC-07).

    A new team carries the mark ({"source": "highlightly"}); an NFL, MLB, NBA or NHL one must
    be in the built-in list. A team without the mark was saved by an earlier setup: it is kept
    as it is here, also when its league is no longer on the list, and run() refuses it unless
    that setup saved it (R-VLC-19).
    """
    if not isinstance(raw, list):
        raise BadAnswer("Teams must be a list of team blocks.")
    if len(raw) > TEAMS_MAX:
        raise BadAnswer(f"Please name {TEAMS_MAX} teams at most.")
    out = []
    for entry in raw:
        if not isinstance(entry, dict):
            raise BadAnswer("Each team must be a block of name, sport, league and id.")
        name = " ".join(no_hidden(str(entry.get("name") or "")).split())[:60]
        sport, league = str(entry.get("sport") or ""), str(entry.get("league") or "")
        team_id = str(entry.get("id") or "")
        if not name:
            raise BadAnswer("Each team needs a name.")
        unlisted = (sport, league) not in _LEAGUE_PAIRS
        if unlisted and (is_new_team(entry) or not all(
                re.fullmatch(r"[a-z0-9][a-z0-9.\-]{0,29}", w) for w in (sport, league))):
            raise BadAnswer("Each team's sport and league must be one of the listed leagues.")
        if not re.fullmatch(r"\d{1,10}", team_id):
            raise BadAnswer("Each team needs its team id (a number).")
        abbr = no_hidden(str(entry.get("abbreviation") or "")).strip()[:8]
        team = {"name": name, "sport": sport, "league": league, "id": team_id,
                "abbreviation": abbr}
        if is_new_team(entry):
            lg = LEAGUE_BY_PAIR[(sport, league)]
            if lg.get("builtin") and _builtin_team(lg["key"], team_id) is None:
                raise BadAnswer(f"{name} is not one of the {lg['name']} teams.")
            if not lg.get("builtin"):
                team["abbreviation"] = ""  # WNBA and soccer tables give no short code
            team[SOURCE_MARK[0]] = SOURCE_MARK[1]
        elif entry.get(SOURCE_MARK[0]) not in (None, ""):
            raise BadAnswer("A team carries a mark Setup does not know.")
        if not _same_team_in(team, out):  # the same team named twice is saved once
            out.append(team)
    over = over_limits(out)
    if over:
        raise BadAnswer(over[0])
    return out


def over_limits(teams):
    """Return the notices a list of saved teams breaks R-VLC-07 by ([] when within it).

    A team to pick again counts toward its league, and so does one whose league is not on
    the list (counted by its own sport and league words).
    """
    by_league = {}
    for team in teams:
        if isinstance(team, dict):
            by_league.setdefault((team.get("sport"), team.get("league")), []).append(team)
    lines = []
    if len(teams) > TEAMS_MAX or len(by_league) > LEAGUES_MAX:
        lines.append(f"You have {len(teams)} teams saved in {len(by_league)} leagues, and the "
                     f"card now follows {LEAGUES_MAX} leagues at most, one team in each.")
    for group in by_league.values():
        if len(group) > 1:
            lines.append(f"{len(group)} saved teams are in {league_name(group[0])}, and the "
                         "card now follows one team in each league.")
    return lines


def unsaved_old_team(sent, saved):
    """Return a sent team without the mark that is not already saved, or None (R-VLC-19)."""
    held = {(t.get("sport"), t.get("league"), str(t.get("id")))
            for t in saved if isinstance(t, dict)} if isinstance(saved, list) else set()
    for team in sent if isinstance(sent, list) else []:
        if not is_new_team(team) and (team["sport"], team["league"], team["id"]) not in held:
            return team
    return None


def _same_team_in(team, teams):
    """Tell whether `teams` already holds this team.

    The same league and id, or the same league and name in any letters, counts as held
    (a team listed or named twice is kept once).
    """
    name = " ".join(team["name"].split()).casefold()
    return any(t.get("sport") == team.get("sport") and t.get("league") == team.get("league")
               and (t["id"] == team["id"] or " ".join(t["name"].split()).casefold() == name)
               for t in teams)


# R-VLC-18: what a team list that cannot be offered says, by its reason (contract section 7)
TEAM_PROBLEMS = {
    "unknown-league": "That league is not on the list.",
    "no-key": "This league's teams are read with your Highlightly key, and none is added. "
              "Type it in the key box, or add it later in Settings.",
    "refused": "Highlightly refused the key. Check that it was copied whole, then save it "
               "again.",
    "limit": "Today's free Highlightly requests are used up. Try again tomorrow.",
    "hold": "Highlightly asked for a pause. Try again in an hour.",
    "wait": "The team list could not be read a moment ago. Try again in a few minutes.",
    "unreadable": "The team list could not be read just now. Try again.",
    "empty": "No teams were found for this league just now.",
    "needs-key-route": "This league's teams are read with your Highlightly key.",
    "not-installed": "This league's teams are read after the install.",
}


def teams_answer(key, teams=None, why="", last_season=False):
    """Return one team list's answer in the shape the page and the typed questions read."""
    teams = list(teams or [])
    return {"ok": not why and bool(teams), "league": key, "teams": teams,
            "last_season": bool(last_season) and not why, "why": why,
            "problem": TEAM_PROBLEMS.get(why, "")}


def leagues_within_limit(cfg, answers, teams):
    """After the person picked teams, fit the saved league list to them.

    R-VLC-07: nothing over the limits is saved for sports once the person has picked, and a
    listed league holding a kept team is always among the saved leagues, so no team is later
    dropped for its league (audit finding 2). A skip (`teams` None) leaves them as they are.
    """
    if not isinstance(teams, list):
        return
    keys = answers.get("sports_leagues")
    keys = keys if isinstance(keys, list) else []
    held = {lg["key"] for lg in (league_of(t) for t in teams) if lg}
    missing = [lg["key"] for lg in SPORTS_LEAGUES if lg["key"] in held - set(keys)]
    if not missing and len(keys) <= LEAGUES_MAX:
        return
    kept = keys + missing
    if len(kept) > LEAGUES_MAX:
        kept = [k for k in kept if k in held][:LEAGUES_MAX]
    answers["sports_leagues"] = kept
    put_dotted(cfg, "sports_leagues", kept)
