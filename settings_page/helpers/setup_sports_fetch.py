"""One league's teams to pick from, read with the person's own Highlightly key.

NFL, MLB, NBA and NHL teams come from the built-in list with no request; WNBA and soccer
teams from the league's current table (one counted request, saved by sports_store.py).
The key goes only in the x-rapidapi-key header and is never kept. A redirect is never
followed, so the key never travels to another address.
"""

import json
import re
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from setup_basics import no_hidden
from setup_sports_lists import HIGHLIGHTLY_TIMEOUT, sports_module, teams_answer
from setup_web import FETCH_MAX_BYTES


def clock_now():
    """Return the time now, in UTC (the sports seasons and the shared count; tests fix it)."""
    return datetime.now(timezone.utc)


def sports_store(folder):
    r"""Return the shared count and saved answers of one install folder, in `<folder>\data`.

    Always the folder the caller was given (R-VLC-15), never this file's own install folder:
    run from the repo that would be Assistant's own data. The clock is looked up at each use.
    """
    return sports_module("sports_store").SportsStore(Path(folder) / "data",
                                                      now=lambda: clock_now())


def highlightly_open(url, headers, timeout=HIGHLIGHTLY_TIMEOUT):
    r"""Send one GET to Highlightly; return (status, headers with names in lower case, body).

    Built on an opener that follows no redirect (R-VLC-14): a redirect comes
    back as its own status, a failure, so the key never travels to another address. Only
    Highlightly's own address is opened, and an error answer's body is never read. Raises
    OSError when no answer came back.
    """
    base = sports_module("sports_leagues").BASE
    if not str(url).startswith(base + "/"):
        raise ValueError("only Highlightly is asked")
    request = urllib.request.Request(url, headers=dict(headers, Accept="application/json"),
                                     method="GET")
    from setup_page import keys  # noqa: PLC0415  (the page's one keys.py; loaded when needed)

    opener = urllib.request.build_opener(keys.NoRedirect)
    try:
        with opener.open(request, timeout=timeout) as answer:
            status = getattr(answer, "status", None) or answer.getcode()
            heads = {str(k).lower(): v for k, v in answer.headers.items()}
            return status, heads, answer.read(FETCH_MAX_BYTES)
    except urllib.error.HTTPError as refused:
        heads = {str(k).lower(): v for k, v in (refused.headers or {}).items()}
        refused.close()  # its body is never read
        return refused.code, heads, b""


def _table_teams(data):
    """Return a WNBA or soccer table's teams, each once, sorted by name; None if no table.

    Each is {"name", "id", "abbreviation": ""}; WNBA names lose the " Women" ending.
    """
    if not isinstance(data, dict) or not isinstance(data.get("groups"), list):
        return None
    leagues = sports_module("sports_leagues")
    seen, teams = set(), []
    for group in data["groups"]:
        rows = group.get("standings") if isinstance(group, dict) else None
        for row in rows if isinstance(rows, list) else []:
            team = row.get("team") if isinstance(row, dict) else None
            if not isinstance(team, dict):
                continue
            team_id = str(team.get("id") or "")
            name = leagues.plain_name(no_hidden(str(team.get("name") or "")))[:60]
            if re.fullmatch(r"\d{1,10}", team_id) and name and team_id not in seen:
                seen.add(team_id)
                teams.append({"name": name, "id": team_id, "abbreviation": ""})
    return sorted(teams, key=lambda t: t["name"].casefold())


def _slim(value):
    """Return a table answer without its logos and plan block (contract section 5)."""
    if isinstance(value, dict):
        return {k: _slim(v) for k, v in value.items() if k not in ("logo", "plan")}
    if isinstance(value, list):
        return [_slim(v) for v in value]
    return value


def _season_teams(lg, season, api_key, store, again, new_key=False):
    """Return one season's table teams ([] for an empty table) or the reason none came.

    A saved table of that season is used whatever its age unless `again` (R-VLC-15). The
    request is counted before it is sent; a failure waits 5 minutes and is never saved.
    A `new_key` (typed, not yet saved) is tried even while the refused mark stands: the mark
    is taken away first, and a refusal of the new key sets it again (audit finding 1).
    """
    name = f"{lg['key']}:{season}"
    if not again:
        saved = store.saved("tables", name)
        teams = _table_teams(saved.get("body")) if isinstance(saved, dict) else None
        if teams is not None:
            return teams
    path = lg["path"] + "/standings"
    params = {"leagueId": lg["league_id"], "season": season}
    request = sports_module("sports_store").request_name(path, params)
    stop = store.why_not(request)
    if stop == "refused" and new_key:
        store.clear_refused()
        stop = store.why_not(request)
    if stop:
        return stop
    if not store.take(request):
        return store.why_not(request) or "limit"
    url = (sports_module("sports_leagues").BASE + path + "?"
           + urllib.parse.urlencode(params))
    try:
        status, heads, body = highlightly_open(url, {"x-rapidapi-key": api_key},
                                                HIGHLIGHTLY_TIMEOUT)
    except Exception:  # boundary: no answer came; its words may quote the key, so never kept
        store.give_back()
        store.failed(request)
        return "unreadable"
    heads = {str(k).lower(): v for k, v in (heads or {}).items()}
    store.answered(request, status, heads.get("x-ratelimit-requests-remaining"))
    if status in (401, 403):
        return "refused"
    if status == 429:
        return "hold"
    if not isinstance(status, int) or not 200 <= status < 300:
        return "unreadable"
    try:
        data = json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, ValueError, AttributeError):
        data = None
    teams = _table_teams(data)
    if teams is None:
        store.failed(request)
        return "unreadable"
    if store.save("tables", name, {"body": _slim(data)}) is None:
        store.failed(request)  # a good answer that could not be saved: not asked again at once
    return teams


def league_teams(key, typed_key="", again=False, folder=None, new_key=False):
    r"""Return one league's teams to pick from (R-VLC-17, R-VLC-18; contract section 7).

    {"ok", "league", "teams": [{"name", "id", "abbreviation"}], "last_season", "why",
    "problem"}. NFL, MLB, NBA and NHL come from the built-in list with no request and no key.
    WNBA and soccer come from the league's current table, read with `typed_key` (the key goes
    only in the x-rapidapi-key header), counted and saved in `<folder>\data`; an empty table
    lists last season's teams. With no folder (before the install) nothing is sent.
    `new_key`: the key was typed just now, so a refused mark does not stop it.
    """
    try:
        leagues = sports_module("sports_leagues")
    except (ImportError, OSError, SyntaxError):  # boundary: the league list is missing
        return teams_answer(key, why="unknown-league")
    lg = leagues.league(key)
    if lg is None:
        return teams_answer(key, why="unknown-league")
    if lg["builtin"]:
        teams = [{"name": t["name"], "id": str(t["id"]),
                  "abbreviation": str(t.get("abbreviation") or "")}
                 for t in leagues.builtin_teams(key)]
        return teams_answer(key, teams, "" if teams else "empty")
    if folder is None:
        return teams_answer(key, why="not-installed")
    api_key = typed_key.strip() if isinstance(typed_key, str) else ""
    if not api_key:
        return teams_answer(key, why="no-key")
    store = sports_store(folder)
    season = leagues.season(key, clock_now())
    teams = _season_teams(lg, season, api_key, store, again, new_key)
    if isinstance(teams, str):
        return teams_answer(key, why=teams)
    if teams:
        return teams_answer(key, teams)
    older = _season_teams(lg, season - 1, api_key, store, False,  # R-VLC-18: last season's
                          new_key)
    if isinstance(older, str):
        return teams_answer(key, why=older)
    return teams_answer(key, older, "" if older else "empty", last_season=True)


def clear_refused(folder):
    """Clear the refused mark in `folder`'s data once a new key is saved (R-VLC-14)."""
    try:
        sports_store(folder).clear_refused()
    except (ImportError, OSError, SyntaxError, AttributeError):  # boundary: no shared store
        pass
