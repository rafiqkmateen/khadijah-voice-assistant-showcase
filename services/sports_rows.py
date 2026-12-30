"""One game from Highlightly into one card row, for services/sports.py.

A team's options (services/sports_team_lists.py) say what differs between the two team lists.
Plain: the time comes in as a value, and nothing is read, sent or saved.
"""

import functools
import logging
import re
from datetime import datetime, timedelta, timezone

from services.sports_leagues import card_name, card_text
from util import logutil

log = logging.getLogger("assistant.sports")
_log_once = functools.partial(logutil.log_once, log)

STALE_LIVE = timedelta(minutes=15)  # a live game from an answer older than this says so
STARTED_WINDOW = timedelta(hours=6)  # "started a short while ago"
# what a bad answer can raise
ANSWER_ERRORS = (KeyError, TypeError, ValueError, AttributeError, IndexError, ArithmeticError)

# State words, matched case-blind. A word not listed is judged by the game's start time.
_PRE = {"scheduled", "not started", "to be announced", "tba"}
_LIVE = {"in progress", "end period", "half time", "halftime", "rain delay", "first half",
         "second half", "extra time", "break time", "penalties", "interrupted"}
_POST = {"finished", "final", "ft", "aet", "after extra time", "after penalties"}
_SKIP = {"postponed", "cancelled", "canceled", "abandoned"}

_CLOCK_TEXT = re.compile(r"\b(AM|PM)\b")  # a report still giving the start time, not the clock


def when(text):
    """Return a game's date as an aware time, or None when it cannot be read."""
    try:
        moment = datetime.fromisoformat(str(text).replace("Z", "+00:00"))
    except ValueError:
        return None
    return moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)


def slim(g, extra=()):
    """Keep the parts of a game the card uses, and any `extra`, so the saved file stays small."""
    keep = ("id", "date", "round", "state", "homeTeam", "awayTeam", *extra)
    out = {k: g[k] for k in keep if k in g}
    for side in ("homeTeam", "awayTeam"):
        if isinstance(out.get(side), dict):
            out[side] = {k: out[side].get(k) for k in ("id", "name")}
    return out


def _word(g):
    """Return a game's state word as sent, and in lower case."""
    word = str((g.get("state") or {}).get("description") or "").strip()
    return word, word.lower()


def _kind(low):
    """Say what a known state word means: pre, in, post or skip; None for a word not listed."""
    if low in _SKIP:
        return "skip"
    if low in _POST or low.startswith("finished"):
        return "post"
    if low in _LIVE:
        return "in"
    if low in _PRE:
        return "pre"
    return None


def _state(g, now):
    """Return pre, in or post, or None when the game is not shown at all."""
    word, low = _word(g)
    start = when(g.get("date"))
    kind = _kind(low)
    if kind == "skip":
        return None
    if kind == "post":
        return kind
    if kind == "in":  # called in play: live only while its start is a short while ago
        return "in" if start and timedelta(0) <= now - start < STARTED_WINDOW else None
    if kind == "pre":  # a game not yet played whose start has passed is never Next
        return "pre" if start and start > now else None
    _log_once(("sports state word", low), "Sports: state word %r is not known; judged by start",
              word)
    if start is None:
        return None
    if start > now:
        return "pre"
    return "in" if now - start < STARTED_WINDOW else None


def _started_in_window(g, now):
    """Tell started_unfinished's answer; a malformed game raises."""
    start = when(g.get("date"))
    if start is None or not timedelta(0) <= now - start < STARTED_WINDOW:
        return False
    return _kind(_word(g)[1]) not in ("post", "skip")


def started_unfinished(g, now):
    """Tell whether a game started under STARTED_WINDOW ago and is not finished or called off.

    False for a malformed game.
    """
    try:
        return isinstance(g, dict) and _started_in_window(g, now)
    except ANSWER_ERRORS:
        return False


def _pair(text):
    """Read '3 - 2' as (3, 2), or None."""
    try:
        a, b = str(text).split("-")
        return int(a), int(b)
    except (ValueError, TypeError):
        return None


def _score(g):
    """Return the score as (home, away), or None when it cannot be read."""
    score = (g.get("state") or {}).get("score") or {}
    if isinstance(score.get("current"), str):
        return _pair(score["current"])
    home, away = score.get("homeTeam"), score.get("awayTeam")
    if isinstance(home, list) and isinstance(away, list) and (home or away):
        try:
            return sum(int(x) for x in home), sum(int(x) for x in away)
        except (TypeError, ValueError):
            return None
    return None


def _clock(seconds):
    """Write seconds as m:ss."""
    m, s = divmod(int(seconds), 60)
    return f"{m}:{s:02d}"


def _says_overtime(g, score):
    """Tell whether a finished game's state word or its score speaks of overtime."""
    low = _word(g)[1]
    return "over time" in low or "overtime" in low or bool(score.get("overTime"))


def _status(t, g, state):
    """Return the status: Final and its forms when finished, the report or the clock in play.

    A report saying only "In Progress" tells nothing, so the period and clock are shown.
    """
    st = g.get("state") or {}
    score = st.get("score") or {}
    report = str(st.get("report") or "").strip()
    try:
        period = int(st.get("period") or 0)
    except (TypeError, ValueError):
        period = 0
    league = t["league"]
    if state == "post":
        if league == "MLS":
            return "FT"
        if league == "MLB":
            return report if report.startswith("Final") else "Final"
        if league == "NFL":
            return "Final/OT" if score.get("firstOvertimePeriod") else "Final"
        if league == "NBA":
            quarters = max(len(score.get("homeTeam") or []), len(score.get("awayTeam") or []))
            over = t.get("overtime_words") and _says_overtime(g, score)
            return "Final/OT" if over or max(period, quarters) >= 5 else "Final"
        if league == "NHL":
            regular = str(g.get("round") or "").lower() in ("regular-season", "preseason")
            if period == 5 and regular:
                return "Final/SO"
            return "Final/OT" if period >= 4 else "Final"
        return "Final"
    low = report.lower()
    says = report and low != "in progress" and not low.startswith(("scheduled", "final"))
    if says and not _CLOCK_TEXT.search(report):
        return report
    clock = st.get("clock")
    if league == "MLS" and isinstance(clock, (int, float)) and clock > 0:
        return f"{int(clock)}'"
    if period >= 1 and league in ("NFL", "NBA", "NHL"):
        if league == "NHL":
            name = {4: "OT", 5: "SO"}.get(period, f"P{period}")
        else:
            name = "OT" if period > 4 else f"Q{period}"
        if isinstance(clock, (int, float)) and clock > 0:
            return f"{name} {_clock(clock)}"
        return name
    word = _word(g)[0]
    return word if word and word.lower() not in ("scheduled", "finished") else "Live"


def opp_name(t, them):
    """Return the other side's name: for MLS its short name from the team's "short_names".

    Any other name is given as it is.
    """
    name = str(them.get("name") or "?")
    if t["league"] == "MLS":
        return (t.get("short_names") or {}).get(name, name)
    return name


def _row(t, g, now):
    """Return one game as a card row, or None when the game is not shown."""
    home, away = g.get("homeTeam") or {}, g.get("awayTeam") or {}
    if not isinstance(g.get("date"), str) or when(g["date"]) is None:
        return None  # a game with no readable date is not shown
    if str(home.get("id")) == str(t["id"]):
        at_home, them = True, away
    elif str(away.get("id")) == str(t["id"]):
        at_home, them = False, home
    else:
        return None
    state = _state(g, now)
    if state is None:
        return None
    opponent = opp_name(t, them)
    row = {
        "id": str(g.get("id", "")),
        "date": g.get("date", ""),
        "opp": ("vs " if at_home else "@ ") + opponent,
        "state": state,
        "status": "",
        "score": "",
        "result": "",
    }
    if state == "pre":
        row["status"] = str((g.get("state") or {}).get("report") or _word(g)[0])
        return row
    row["status"] = _status(t, g, state)
    pair = _score(g)
    if pair is None:
        row["score"] = row["opp"]  # never an empty line
        return row
    us, they = pair if at_home else pair[::-1]
    row["score"] = f"{t.get('label') or t['name']} {us} - {opponent} {they}"  # our name first
    if state == "post":
        if us == they:
            pens = _pair(((g.get("state") or {}).get("score") or {}).get("penalties"))
            if pens and pens[0] != pens[1]:  # decided on penalties (home first): not a tie
                us, they = pens if at_home else pens[::-1]
        row["result"] = "W" if us > they else "L" if us < they else "T"
    return row


def _tidied(g):
    """Return a copy of a game with its names, report and state word tidied for the card.

    Only blocks are touched, so a malformed game stays malformed and is skipped.
    """
    out = dict(g)
    for side in ("homeTeam", "awayTeam"):
        if isinstance(g.get(side), dict):
            out[side] = dict(g[side], name=card_name(g[side].get("name")))
    state = g.get("state")
    if isinstance(state, dict):
        out["state"] = dict(state, report=card_text(state.get("report"), 80),
                            description=card_text(state.get("description"), 40))
    return out


def _safe_row(t, g, now):
    """Return one game's row, or None when the game is malformed (it is skipped, rule F)."""
    try:
        return _row(t, _tidied(g) if t.get("tidy") else g, now)
    except ANSWER_ERRORS:
        _log_once(("sports bad game", t["name"]), "Sports: a malformed %s game was skipped",
                  t["name"])
        return None


def _as_of(saved):
    """Return the note for a live game from an old answer: ' \u00b7 as of HHMM', laptop time."""
    moment = datetime.fromtimestamp(saved, timezone.utc).astimezone()
    return " \u00b7 as of " + moment.strftime("%H%M")


def _mark_old(t, row, saved):
    """Say on a live row how old its answer is: apart as `as_of`, ISO UTC, or in the status."""
    if t.get("as_of"):
        moment = datetime.fromtimestamp(saved, timezone.utc)
        row["as_of"] = moment.strftime("%Y-%m-%dT%H:%M:%SZ")
    else:
        row["status"] += _as_of(saved)


def pick(t, lists, now):
    """Return the last and next game from the saved lists: joined by id, sorted by date."""
    games = {}
    for entry in lists:
        for g in (entry or {}).get("games") or []:
            if isinstance(g, dict):
                games.setdefault(str(g.get("id")), (g, entry["t"]))
    rows = []
    for g, saved in games.values():
        row = _safe_row(t, g, now)
        if row and row["state"] == "in" and now.timestamp() - saved > STALE_LIVE.total_seconds():
            _mark_old(t, row, saved)  # it could not be refreshed
        if row:
            rows.append(row)
    rows.sort(key=lambda r: when(r["date"]) or datetime.min.replace(tzinfo=timezone.utc))
    live = [r for r in rows if r["state"] == "in"]
    done = [r for r in rows if r["state"] == "post"]
    upcoming = [r for r in rows if r["state"] == "pre"]
    last = live[-1] if live else (done[-1] if done else None)
    return last, (upcoming[0] if upcoming else None)
