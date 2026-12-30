"""The sports leagues setup offers and the card reads, with Highlightly's own words for each.

Shared by the sports card (services/sports.py), setup's typed questions and setup's page server
(setup 1.0.11, R-VLC-07, R-VLC-16, R-VLC-17, R-VLC-19). One league list: `key`, `sport`,
`league` and `name` are the words saved teams carry, so old and new teams find the same league;
`path`, `league_type` or `league_id`, the season rule and the table kind are Highlightly's.
The built-in teams of the four leagues with fixed teams are in sports_teams.json beside this
file, read when asked. Standard library only; nothing is read or written on import.
"""

import json
import re
from pathlib import Path

BASE = "https://sports.highlightly.net"
LEAGUES_MAX = 6  # leagues a person may pick
TEAMS_MAX = 6  # teams a person may pick: one a league
SOURCE_KEY = "source"  # the mark a team saved by setup 1.0.11 or later carries
SOURCE = "highlightly"
TEAMS_FILE = Path(__file__).with_name("sports_teams.json")


def _entry(key, sport, league, name, path, league_type, league_id, season_rule, standings):
    """Return one league entry; a league with a league type has a built-in team list."""
    return {"key": key, "sport": sport, "league": league, "name": name, "path": path,
            "league_type": league_type, "league_id": league_id, "season_rule": season_rule,
            "standings": standings, "builtin": league_type is not None}


LEAGUES = (
    _entry("nfl", "football", "nfl", "American football: NFL", "/american-football", "NFL",
           None, "nfl", "division"),
    _entry("mlb", "baseball", "mlb", "Baseball: MLB", "/baseball", "MLB", None, "year",
           "division"),
    _entry("nba", "basketball", "nba", "Basketball: NBA", "/nba", "NBA", None, "winter",
           "division"),
    _entry("wnba", "basketball", "wnba", "Basketball: WNBA", "/basketball", None, 11847,
           "year", "conference"),
    _entry("nhl", "hockey", "nhl", "Ice hockey: NHL", "/nhl", "NHL", None, "winter",
           "division"),
    _entry("mls", "soccer", "usa.1", "Soccer: MLS", "/football", None, 216087, "year",
           "conference"),
    _entry("premier-league", "soccer", "eng.1", "Soccer: English Premier League", "/football",
           None, 33973, "europe", "league"),
    _entry("la-liga", "soccer", "esp.1", "Soccer: La Liga (Spain)", "/football", None, 119924,
           "europe", "league"),
    _entry("bundesliga", "soccer", "ger.1", "Soccer: Bundesliga (Germany)", "/football", None,
           67162, "europe", "league"),
    _entry("serie-a", "soccer", "ita.1", "Soccer: Serie A (Italy)", "/football", None, 115669,
           "europe", "league"),
    _entry("ligue-1", "soccer", "fra.1", "Soccer: Ligue 1 (France)", "/football", None, 52695,
           "europe", "league"),
)
_BY_KEY = {entry["key"]: entry for entry in LEAGUES}
_BY_WORDS = {(entry["sport"], entry["league"]): entry for entry in LEAGUES}
# hidden direction and zero-width characters, which flip or hide words on the card (the
# zero-width joiners U+200C-D are kept: some scripts and emoji need them)
_HIDDEN = re.compile("[\u061c\u200b\u200e\u200f\u202a-\u202e\u2060\u2066-\u2069\ufeff]")


def league(key):
    """Return a copy of one league's entry, or None for a key not on the list."""
    entry = _BY_KEY.get(key) if isinstance(key, str) else None
    return dict(entry) if entry else None


def league_for(sport, league):
    """Return a copy of the entry a saved team's sport and league words point to, or None."""
    entry = _BY_WORDS.get((sport, league)) if isinstance(sport, str) else None
    return dict(entry) if entry else None


def key_for_type(word):
    """Return the key of the league whose Highlightly type is exactly `word`, or None."""
    if not isinstance(word, str):
        return None
    return next((entry["key"] for entry in LEAGUES if entry["league_type"] == word), None)


def season(key, now):
    """Return the season to ask Highlightly for (R-VLC-16); `now` is an aware UTC time.

    NFL: the year, but January and February the year before. MLB, MLS and WNBA: the year.
    NBA and NHL: the year after from July. European leagues: the year a season starts, so the
    year from July and the year before from January to June. An unknown key raises KeyError.
    """
    rule = _BY_KEY[key]["season_rule"]
    year, month = now.year, now.month
    if rule == "nfl":
        return year - 1 if month <= 2 else year
    if rule == "winter":
        return year + 1 if month >= 7 else year
    if rule == "europe":
        return year if month >= 7 else year - 1
    return year


def _read_teams(key):
    """Return the data file's teams for one league as a list of dicts; [] when not readable."""
    try:
        data = json.loads(TEAMS_FILE.read_text(encoding="utf-8"))
        teams = data["leagues"][key]
    except (OSError, ValueError, KeyError, TypeError):
        return []
    if not isinstance(teams, list):
        return []
    return [dict(t) for t in teams if isinstance(t, dict) and isinstance(t.get("name"), str)]


def builtin_teams(key):
    """Return copies of a league's built-in teams, sorted by full name (case-blind).

    [] for a league without a built-in list, a key not on the list, or a missing or broken
    data file; never raises.
    """
    entry = _BY_KEY.get(key) if isinstance(key, str) else None
    if not entry or not entry["builtin"]:
        return []
    return sorted(_read_teams(key), key=lambda t: t["name"].casefold())


def builtin_team(key, team_id):
    """Return a copy of one built-in team by its id (a number or a digit text), or None."""
    want = str(team_id).strip()
    if isinstance(team_id, bool) or not want:
        return None
    for team in builtin_teams(key):
        if str(team.get("id")) == want:
            return team
    return None


def plain_name(name):
    """Return a team name with its spacing tidied and a trailing " Women" removed."""
    words = " ".join(str(name).split())
    if words.endswith(" Women"):
        words = words[: -len(" Women")].strip()
    return words


def card_text(value, limit=None):
    """Return card text without hidden characters, its spacing tidied ("" when not text)."""
    if value is None or isinstance(value, (dict, list)):
        return ""
    text = " ".join(_HIDDEN.sub("", str(value)).split())
    return text[:limit] if limit else text


def card_name(value):
    """Return a team name for the card: plain text, without the service's " Women" ending."""
    return plain_name(card_text(value))[:60]


def is_new_team(team):
    """Tell whether a saved team carries the mark; never judged by its id (R-VLC-19)."""
    return isinstance(team, dict) and team.get(SOURCE_KEY) == SOURCE


def new_team(key, team_id, name, abbreviation=""):
    """Return a team as setup saves it in config.json `sports_teams`, the mark included.

    `sport` and `league` are the league list's words; the id is a digit text; the short code
    is at most 8 characters, and empty for a league without a built-in list (WNBA, soccer).
    An unknown key raises KeyError.
    """
    entry = _BY_KEY[key]
    abbr = " ".join(str(abbreviation or "").split())[:8] if entry["builtin"] else ""
    return {"name": " ".join(str(name).split()), "sport": entry["sport"],
            "league": entry["league"], "id": str(team_id).strip(), "abbreviation": abbr,
            SOURCE_KEY: SOURCE}
