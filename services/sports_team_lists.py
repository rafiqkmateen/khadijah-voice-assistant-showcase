"""A team's shape, what is asked for it, and the names its answers are saved under.

For services/sports.py, which reads one of two lists: config.json "sports_card_teams", whose
blocks are used as they are, or "sports_teams", the teams picked at setup, which card_team()
puts in the same shape. The fields only card_team() sets are options, and a missing one always
means the first list's behaviour:
  key, league_name, table: the league's key, its name and its table's kind (division,
    conference or league); label: our side's name in a score line;
  saved_as: the name the games are saved under; page_size: the games asked for at once;
  extra: more parts of a game to save;
  tidy: hidden characters and odd spacing are taken out; as_of: an old live game carries the
    time apart; overtime_words: a state word can say overtime;
  stop: the line shown instead of reading the team.
Plain: the time comes in as a value, and nothing is read, sent or saved.
"""

import functools
import logging
import re

from services import sports_leagues
from util import logutil

log = logging.getLogger("assistant.sports")
_log_once = functools.partial(logutil.log_once, log)

PAGE_SIZE = 100
# the league word the card's rules go by, for each sport of the league list
_RULE_WORDS = {"football": "NFL", "baseball": "MLB", "basketball": "NBA", "hockey": "NHL",
               "soccer": "MLS"}
_SLUG = re.compile(r"^[a-z][a-z0-9.\-]{0,30}$")  # a saved team's sport and league words
_TEAM_ID = re.compile(r"^\d{1,12}$")


def season_for(league, now, key=None):
    """Return the season to ask for, by the league list's rule; the year for a league not on it.

    `league` is a team's league word as written; `key` its league's key, when the team has one.
    """
    key = key or sports_leagues.key_for_type(league)
    return sports_leagues.season(key, now) if key else now.year


def by_league_id(t):
    """Tell whether a team's table is asked by league number and answered in "groups"."""
    return t["league"] == "MLS" or t.get("table") == "conference"


def list_name(t, side, season):
    """Return the name one side's games are saved under."""
    return f"{t.get('saved_as') or t['name']}:{side}:{season}"


def game_params(t, side, season):
    """Return the values asked for one side's games."""
    params = {f"{side}TeamId": t["id"], "season": season}
    if t.get("page_size"):
        params["limit"] = t["page_size"]
    if t.get("league_id"):
        params["leagueId"] = t["league_id"]
    return params


def table_name(t, season):
    """Return the name a team's table is saved under: its league's, when it has a key."""
    return f"{t.get('key') or t['name']}:{season}"


def table_request(t, season):
    """Return the path and the values asked for a team's table."""
    if by_league_id(t):
        params = {"leagueId": t["league_id"], "season": season}
    else:
        params = {"leagueType": t["league"], "year": season, "limit": 10}
    return t["path"] + "/standings", params


# ---------------------------------------------------------------------------------------------
# The teams picked at setup
# ---------------------------------------------------------------------------------------------


def _checked(entry):
    """Return one config.json "sports_teams" entry, tidied, or None when it is no team."""
    if not isinstance(entry, dict):
        _log_once(("sports teams", "block"), "Sports: a sports_teams entry is not a block")
        return None
    name = sports_leagues.card_name(entry.get("name"))
    sport, league = str(entry.get("sport") or ""), str(entry.get("league") or "")
    team_id = str(entry.get("id") or "").strip()
    if not (name and _SLUG.match(sport) and _SLUG.match(league) and _TEAM_ID.match(team_id)):
        _log_once(("sports teams", "shape"),
                  "Sports: a sports_teams entry needs a name, a sport, a league and an id")
        return None
    team = {"name": name, "sport": sport, "league": league, "id": team_id,
            "abbreviation": sports_leagues.card_text(entry.get("abbreviation"), 8)}
    if sports_leagues.is_new_team(entry):
        team[sports_leagues.SOURCE_KEY] = sports_leagues.SOURCE
    return team


def saved_teams(raw):
    """Return config.json "sports_teams", checked: each with a name, sport, league and id.

    A team keeps its mark ("source") when it has one; one saved by an earlier setup stays,
    unmarked. An entry of the wrong shape is left out with one line in the server log. A team
    saved twice (the same league and id, or the same league and name in any letters) counts
    once. None is cut for its league or its number (R-VLC-07, R-VLC-19).
    """
    if not isinstance(raw, list):
        if raw not in (None, ""):
            _log_once(("sports teams", "list"), "Sports: config.json sports_teams is not a list")
        return []
    teams = []
    for team in map(_checked, raw):
        if team and not any(
                (t["sport"], t["league"]) == (team["sport"], team["league"])
                and (t["id"] == team["id"] or t["name"].casefold() == team["name"].casefold())
                for t in teams):
            teams.append(team)
    return teams


def card_team(team, league, builtin):
    """Return the shape the card reads for one of saved_teams().

    `league` is its league list entry and `builtin` that league's built-in teams ([] when it
    has none): they give the division, the score-line name and the teams its table is told by.
    """
    members = {str(b.get("id")): b for b in builtin}
    ours = members.get(team["id"], {})
    return {
        "name": team["name"],
        "id": team["id"],
        "path": league["path"],
        "league": _RULE_WORDS[league["sport"]],
        "league_id": league["league_id"],
        "division": ours.get("division"),
        "members": members,
        "key": league["key"],
        "league_name": league["name"],
        "table": league["standings"],
        "label": sports_leagues.card_name(ours.get("short_name")) or team["name"],
        "saved_as": f"{league['key']}:{team['id']}",
        "page_size": PAGE_SIZE,
        "extra": ("week",),
        "tidy": True,
        "as_of": True,
        "overtime_words": True,
    }


def stopped_team(team, line):
    """Return the shape of a team that is not read: the card shows `line` for it."""
    return {"name": team["name"], "stop": line}
