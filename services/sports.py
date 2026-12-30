"""Philly Sports Core: games, scores and division tables from Highlightly (R-SPT-01 to R-SPT-08).

One reader for two team lists: config.json "sports_card_teams", and, only when that is not set,
"sports_teams", the teams picked at setup (R-VLC-02, R-VLC-07, R-VLC-14 to R-VLC-19).
sports_card_data() gives the whole card's answer for the list that applies.

The key is `highlightly_api_key` in the credential store. It is sent only as the `x-rapidapi-key`
header, redirects are not followed, and it is never put in a web address, a file or the log.
Answers are saved on the laptop and every request is counted before it is sent, both by
services/sports_store.py: at most 90 a UTC day, and none for an hour after a 429 answer or a
remaining-requests header of 2 or less. Nothing here reads a file or the network on import.
A team's shape and what is asked for it are in sports_team_lists.py; an answer becomes game rows
in sports_rows.py and a table in sports_tables.py; the leagues are in sports_leagues.py.
"""

import asyncio
import functools
import json
import logging
import weakref
from datetime import datetime, timedelta, timezone

import httpx

import settings
from services import sports_leagues, sports_rows, sports_tables, sports_team_lists
from services.sports_rows import ANSWER_ERRORS as _ERRORS
from services.sports_store import LOCK_TROUBLE, SportsStore, request_name
from util import logutil
from util.config_loader import load_config
from util.runtime import rt

log = logging.getLogger("assistant.sports")

# The first team list: config.json "sports_card_teams" (settings.SPORTS_CARD_TEAMS, the same
# list, filled in place at start-up; empty, no team of it). "soft" teams hide quietly when there is
# nothing to show for them, instead of an error card. path, id and league are Highlightly's;
# league_id narrows a team to one league.
SPORTS_TEAMS = settings.SPORTS_CARD_TEAMS

# a team shows only while a game is live or its next game is this close; past results never count
SPORTS_ACTIVE_DAYS = 14

SPORTS_CACHE_SECONDS = 60  # sports_card_data() keeps the whole card's answer this long
_card_cache = {"t": 0.0, "data": None, "key": ""}  # that answer, and the teams and zone it is for

SPORTS_BASE = sports_leagues.BASE
SPORTS_FOLDER = settings.DATA_DIR  # the store's two files and its lock
SPORTS_TIMEOUT = 12
KEEP_GAMES_IN_PLAY = timedelta(hours=6)
KEEP_GAMES_OUT_OF_PLAY = timedelta(hours=24)
KEEP_GAMES_STARTED = timedelta(minutes=2)  # a list holding a started game that is not finished
KEEP_GAMES_STARTED_SLOW = timedelta(minutes=10)  # the same from SPORTS_SLOW_FROM requests a day
SPORTS_SLOW_FROM = 60
KEEP_TABLE = timedelta(hours=3)
UNAVAILABLE = "Schedule unavailable."
NOT_SET_NOTE = ("No teams are chosen yet for this card. Run Setup again and pick up to six "
                "teams to follow.")
PICK_AGAIN = "Pick this team again in Settings: an earlier setup saved it."
NOT_LISTED = "The card does not read this team's league. Pick a team again in Settings."
NOTICE_REFUSED = "The sports key was refused. Check it in Settings, where a new one can be saved."
NOTICE_NO_KEY = "The sports key is not added yet. Settings adds it."
NOTICE_WAIT = "Newer scores wait for the day's free requests to come back."
_UNREACHED = (httpx.ConnectError, httpx.ConnectTimeout)  # never reached the service: not counted
_name_locks = weakref.WeakKeyDictionary()  # event loop -> {saved answer's name: its lock}
_log_once = functools.partial(logutil.log_once, log)


def current_time():
    """Return the aware UTC time used for keeping times, the usage day, the hold and the season."""
    return datetime.now(timezone.utc)


def sports_active(team, now=None):
    """Tell whether a game is in progress or the next game starts within SPORTS_ACTIVE_DAYS.

    The season calendar is not consulted, so a strike, a playoff run or a late preseason just
    works.
    """
    now = now or current_time()
    last, nxt = team.get("last"), team.get("next")
    if last and last["state"] == "in":
        return True
    nw = sports_rows.when(nxt.get("date")) if nxt else None
    return bool(nw and nw - now <= timedelta(days=SPORTS_ACTIVE_DAYS))


# ---------------------------------------------------------------------------------------------
# The store: the one count, hold and waits, and the saved answers
# ---------------------------------------------------------------------------------------------


async def _off_loop(method, *args, obey_refused=False):
    """Run one SportsStore method in a thread; return its answer and the store's trouble.

    It may wait seconds for the lock or a busy file, and her server must go on meanwhile. Once
    begun it is finished, even when the reading is cancelled, so no hold is lost.
    """
    store = SportsStore(SPORTS_FOLDER, now=current_time, obey_refused=obey_refused)
    call = functools.partial(method, store, *args)
    got = await asyncio.shield(asyncio.get_running_loop().run_in_executor(None, call))
    return got, store.trouble


async def saved_answer(kind, name):
    """Return one saved answer ({"t", ...}) or None."""
    return (await _off_loop(SportsStore.saved, kind, name))[0]


class _Reading:
    """One reading: the key, and every change it makes to the store.

    A team of "sports_card_teams" has a reading of its own; the teams picked at setup share one,
    which stops at a refused key (`obey_refused`) and notes in `held` when the day's limit or a
    hold kept a request back. When the store's lock cannot be had, the reading changes and asks
    nothing more: each new try would wait as long again. The next reading tries afresh.
    """

    def __init__(self, key, obey_refused=False):
        """Keep the key and the option; nothing has gone wrong yet."""
        self.key = key
        self.held = False
        self._obey_refused = obey_refused
        self._stopped = False

    async def change(self, method, *args):
        """Return what one changing SportsStore method answers; None once stopped."""
        if self._stopped:
            return None
        got, trouble = await _off_loop(method, *args, obey_refused=self._obey_refused)
        if trouble:
            _log_once(("sports store", trouble), "Sports: %s", trouble)
            self._stopped = trouble == LOCK_TROUBLE
        return got

    async def take(self, name):
        """Count one request before it is sent; False when it must not be sent."""
        if await self.change(SportsStore.take, name):
            return True
        if self._obey_refused:
            why, _ = await _off_loop(SportsStore.why_not, name, obey_refused=True)
            self.held = self.held or why in ("hold", "limit")
        return False


def _one_at_a_time(name):
    """Return the lock of one saved answer: page loads at once must not ask for it twice."""
    locks = _name_locks.setdefault(asyncio.get_running_loop(), {})
    return locks.setdefault(name, asyncio.Lock())


# ---------------------------------------------------------------------------------------------
# Requests
# ---------------------------------------------------------------------------------------------


def _config():
    """Return config.json, the key included, or {} when it cannot be read; never changed here."""
    try:
        cfg = load_config()
    except (RuntimeError, OSError, ValueError):
        return {}
    return cfg if isinstance(cfg, dict) else {}


def _key(cfg):
    """Return the Highlightly key from the credential store, or an empty text."""
    value = cfg.get("highlightly_api_key")
    return value.strip() if isinstance(value, str) else ""


async def ask(path, params, reading):
    """Send one counted request; return its JSON, or None when not sent or not good."""
    name = request_name(path, params)
    if not reading.key or not await reading.take(name):
        return None
    try:
        r = await rt.http_client.get(
            SPORTS_BASE + path,
            params=params,
            headers={"x-rapidapi-key": reading.key},
            timeout=SPORTS_TIMEOUT,
            follow_redirects=False,
        )
    except (httpx.HTTPError, OSError) as e:  # its text may quote a header: only its type is logged
        if isinstance(e, _UNREACHED):
            await reading.change(SportsStore.give_back)
        await reading.change(SportsStore.failed, name)
        _log_once(("sports request", path, type(e).__name__),
                  "Sports: %s could not be read (%s)", path, type(e).__name__)
        return None
    remaining = r.headers.get("x-ratelimit-requests-remaining")
    if await reading.change(SportsStore.answered, name, r.status_code, remaining):
        _log_once(("sports hold", current_time().strftime("%Y-%m-%d")),
                  "Sports: request limit near, none sent for an hour")
    if not 200 <= r.status_code < 300:
        _log_once(("sports request", path, r.status_code),
                  "Sports: %s answered %s", path, r.status_code)
        return None
    try:
        return r.json()
    except ValueError:
        await reading.change(SportsStore.failed, name)
        _log_once(("sports request", path, "unreadable"), "Sports: %s answer unreadable", path)
        return None


async def _fetch_games(t, side, season, reading):
    """Fetch one side's games (home or away) for the season, every page; None if a page fails."""
    path, params = t["path"] + "/matches", sports_team_lists.game_params(t, side, season)
    games, offset = [], 0
    while True:
        asked = dict(params, offset=offset) if offset else params
        body = await ask(path, asked, reading)
        if not isinstance(body, dict) or not isinstance(body.get("data"), list):
            name = request_name(path, asked)
            if body is not None:  # readable but not a game list
                await reading.change(SportsStore.failed, name)
            if offset and (await _off_loop(SportsStore.waiting, name))[0]:
                # a later page failed: the list waits
                await reading.change(SportsStore.failed, request_name(path, params))
            return None
        page = [g for g in body["data"] if isinstance(g, dict)]
        games += [sports_rows.slim(g, t.get("extra", ())) for g in page]
        offset += len(body["data"])
        try:
            total = int((body.get("pagination") or {}).get("totalCount"))
        except (TypeError, ValueError):
            total = 0
        if not page or offset >= total:
            return games


# ---------------------------------------------------------------------------------------------
# How long a game list is kept
# ---------------------------------------------------------------------------------------------


def _keep(entry, active, now, count):
    """Return how long a saved game list is good for, from what it holds and the day's count."""
    if any(sports_rows.started_unfinished(g, now) for g in entry.get("games") or []):
        # the live pace is eased late in the day
        return KEEP_GAMES_STARTED_SLOW if count >= SPORTS_SLOW_FROM else KEEP_GAMES_STARTED
    return KEEP_GAMES_IN_PLAY if active else KEEP_GAMES_OUT_OF_PLAY


# ---------------------------------------------------------------------------------------------
# The table
# ---------------------------------------------------------------------------------------------


async def division_table(t, season, reading, now):
    """Return the team's table: kept KEEP_TABLE; on failure the saved one, else None.

    None, and nothing asked, for a team with no table to draw.
    """
    if not sports_tables.wanted(t):
        return None
    name = sports_team_lists.table_name(t, season)
    async with _one_at_a_time(("tables", name)):
        entry = await saved_answer("tables", name)
        if entry and now.timestamp() - entry["t"] < KEEP_TABLE.total_seconds():
            return sports_tables.shown(t, entry)
        path, params = sports_team_lists.table_request(t, season)
        body = await ask(path, params, reading)
        found = sports_tables.to_save(t, body)
        saved = found and await reading.change(SportsStore.save, "tables", name, found)
        if body is not None and not saved:
            # readable but no table, or not saved: wait before asking again
            await reading.change(SportsStore.failed, request_name(path, params))
        fresh = sports_tables.shown(t, found) if found else None
        return fresh or (sports_tables.shown(t, entry) if entry else None)


# ---------------------------------------------------------------------------------------------
# One team
# ---------------------------------------------------------------------------------------------


async def _games(t, side, season, reading, active, now, entry):
    """Return one side's games, asked for again when `entry`, the saved ones, is too old."""
    name = sports_team_lists.list_name(t, side, season)
    async with _one_at_a_time(("lists", name)):
        entry = await saved_answer("lists", name) or entry  # another page load may have just asked
        if entry:
            count = (await _off_loop(SportsStore.usage))[0]["count"]
            if now.timestamp() - entry["t"] < _keep(entry, active, now, count).total_seconds():
                return entry
        games = await _fetch_games(t, side, season, reading)
        if games is None:
            return entry
        saved = await reading.change(SportsStore.save, "lists", name, {"games": games})
        if not saved:  # a good answer that could not be saved counts as failed (rule E)
            await reading.change(SportsStore.failed, request_name(
                t["path"] + "/matches", sports_team_lists.game_params(t, side, season)))
        return saved or entry


async def sports_team(t, reading=None):
    """Return one team's last game, next game and division: {name, last, next, division, error}.

    `reading` is the one the teams picked at setup share; without it the team has its own. A
    team with a "stop" line shows it as its error, and nothing is read for it.
    """
    out = {"name": t["name"], "last": None, "next": None, "division": None, "error": ""}
    if t.get("stop"):
        return dict(out, error=t["stop"])
    try:
        now = current_time()
        reading = reading or _Reading(_key(_config()))
        season = sports_team_lists.season_for(t["league"], now, t.get("key"))
        lists = {side: await saved_answer("lists", sports_team_lists.list_name(t, side, season))
                 for side in ("home", "away")}
        last, nxt = sports_rows.pick(t, lists.values(), now)
        active = sports_active({"last": last, "next": nxt}, now)
        for side, entry in lists.items():
            lists[side] = await _games(t, side, season, reading, active, now, entry)
        if all(lists.values()):
            out["last"], out["next"] = sports_rows.pick(t, lists.values(), now)
        else:
            out["error"] = UNAVAILABLE
        if sports_active(out, now) or (out["error"] and not t.get("soft")):
            out["division"] = await division_table(t, season, reading, now)
    except _ERRORS as e:
        _log_once(("sports team", t.get("name"), type(e).__name__),
                  "Sports: %s could not be read (%s)", t.get("name"), type(e).__name__)
        out["error"] = "Could not load this team."
    return out


# ---------------------------------------------------------------------------------------------
# The whole card
# ---------------------------------------------------------------------------------------------


def _picked_teams(saved):
    """Return the shapes the card reads for saved_teams(); it reads the built-in list's file.

    A team saved by an earlier setup, or of a league not on the list, is stopped with its line.
    """
    builtin, teams = {}, []
    for team in saved:
        league = sports_leagues.league_for(team["sport"], team["league"])
        if not sports_leagues.is_new_team(team):
            teams.append(sports_team_lists.stopped_team(team, PICK_AGAIN))
        elif league is None:
            teams.append(sports_team_lists.stopped_team(team, NOT_LISTED))
        else:
            key = league["key"]
            if key not in builtin:
                builtin[key] = sports_leagues.builtin_teams(key)
            teams.append(sports_team_lists.card_team(team, league, builtin[key]))
    return teams


async def _notice(reading):
    """Return the one line for the whole card, the first that applies; "" when none does."""
    if (await _off_loop(SportsStore.usage))[0]["refused"]:
        return NOTICE_REFUSED
    if not reading.key:
        return NOTICE_NO_KEY
    return NOTICE_WAIT if reading.held else ""


async def sports_card_data(zone=""):
    """Return the whole card's answer, kept SPORTS_CACHE_SECONDS for the same teams and zone.

    Any "sports_card_teams", even a mistyped one, means that list alone: {"ok": True, "teams",
    "hidden"}. Else the teams picked at setup: the same with "note" (""), "timezone" (`zone`, a
    checked zone name or "") and "notice" (_notice). With neither, {"ok": False, "teams": [],
    "hidden": 0, "note": NOT_SET_NOTE}. A team shows while a game is live or its next game is
    within SPORTS_ACTIVE_DAYS, or when it could not be read and is not "soft"; the others count
    in "hidden".
    """
    cfg = _config()
    his = bool(SPORTS_TEAMS or cfg.get("sports_card_teams"))
    saved = [] if his else sports_team_lists.saved_teams(cfg.get("sports_teams"))
    if not his and not saved:
        return {"ok": False, "teams": [], "hidden": 0, "note": NOT_SET_NOTE}
    key = _key(cfg)
    cache_key = json.dumps([his, SPORTS_TEAMS if his else [saved, bool(key)], zone],
                           sort_keys=True)
    began = current_time().timestamp()
    if (_card_cache["key"] == cache_key
            and 0 <= began - _card_cache["t"] < SPORTS_CACHE_SECONDS):
        return _card_cache["data"]
    teams = list(SPORTS_TEAMS) if his else await asyncio.to_thread(_picked_teams, saved)
    reading = None if his else _Reading(key, obey_refused=True)
    results = await asyncio.gather(*(sports_team(t, reading) for t in teams))
    shown = [r for t, r in zip(teams, results)
             if sports_active(r) or (r["error"] and not t.get("soft"))]
    data = {"ok": True, "teams": shown, "hidden": len(teams) - len(shown)}
    if not his:
        data.update(note="", timezone=zone, notice=await _notice(reading))
    _card_cache.update(t=began, data=data, key=cache_key)
    return data
