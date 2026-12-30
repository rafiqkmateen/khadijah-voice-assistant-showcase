"""One table answer from Highlightly into a team's standings, for services/sports.py.

Plain: nothing is read, sent or saved.
"""

import functools
import logging
import re

from services.sports_leagues import card_name, card_text
from services.sports_team_lists import by_league_id
from util import logutil

log = logging.getLogger("assistant.sports")
_log_once = functools.partial(logutil.log_once, log)

# A team's division table comes from its own block (config.json "sports_card_divisions", put on the
# team by settings.load()): "division" (the name the card shows), "members" ({"<abbreviation, or
# Highlightly's name for MLB and MLS>": "<label shown>"}) and "short_names" ({"<club name>":
# "<short name>"}, MLS opponents, used by sports_rows.opp_name). Without them, no table.
# A team picked at setup carries "table", its league's kind of table (sports_team_lists.card_team):
# for "division" its "members" are the league's built-in teams by id; for "conference" and "league"
# the whole group is shown.


def _stats(row):
    """Return a table row's figures by lower-case name, abbreviation and description."""
    out = {}
    for s in row.get("statistics") or row.get("stats") or []:
        if not isinstance(s, dict):
            continue
        value = s.get("value", s.get("displayValue"))
        for name in (s.get("displayName"), s.get("abbreviation"), s.get("description")):
            if name:
                out.setdefault(str(name).lower(), value)
    return out


def _first(stats, *names):
    """Return the first of several figures that is there."""
    for name in names:
        if stats.get(name) not in (None, ""):
            return stats[name]
    return None


def _int(value):
    """Return a figure as a whole number, or None."""
    try:
        return int(float(str(value)))
    except (TypeError, ValueError):
        return None


def _played(t, rows):
    """Count games played over a group's rows: wins + losses + ties."""
    total = 0
    for row in rows:
        if "total" in row and "table" not in t:  # soccer
            figures = row.get("total") or {}
            names = ("wins", "draws", "loses")
            total += sum(_int(figures.get(n)) or 0 for n in names)
        else:
            st = _stats(row)
            total += sum(_int(_first(st, *n)) or 0 for n in (("wins", "w"), ("losses", "l"),
                                                             ("ties", "t")))
    return total


def _row_id(row):
    """Return a table row's team id."""
    return (row.get("team") or {}).get("id", row.get("id"))


def _is_me(t, row):
    """Tell whether a table row is the team's own."""
    return str(_row_id(row)) == str(t["id"])


def _wins_draws_losses(figures):
    """Write a soccer row's total figures as a record."""
    return "-".join(str(_int(figures.get(n))) for n in ("wins", "draws", "loses"))


def _record(league, row, st):
    """Return a row's record: the table's own figure, else built from wins, losses and ties."""
    if league == "MLS":
        return _wins_draws_losses(row.get("total") or {})
    record = _first(st, "overall record", "overall", "total")
    if record not in (None, ""):
        return str(record)
    w, lost = _int(_first(st, "wins", "w")), _int(_first(st, "losses", "l"))
    if w is None or lost is None:
        return ""
    if league == "NHL":
        otl = _int(_first(st, "overtime losses", "otl")) or 0
        return f"{w}-{lost}-{otl}, {_int(_first(st, 'points', 'pts')) or 0} PTS"
    ties = _int(_first(st, "ties", "t")) or 0
    return f"{w}-{lost}" + (f"-{ties}" if ties else "")


def _label_by_id(t, row):
    """Return a row's short code when the built-in list puts it in the team's division, or None.

    A team no built-in list has is left out, logged once.
    """
    rid = str(_row_id(row))
    code = (row.get("team") or {}).get("abbreviation")
    known = t["members"].get(rid)
    if known is None:
        _log_once(("sports stranger", t["key"], rid),
                  "Sports: the %s table's team %s (id %s) is not in the built-in list; left out",
                  t["key"], card_text(code or row.get("name"), 12), card_text(rid, 12))
        return None
    if known.get("division") != t["division"]:
        return None
    return code or known.get("abbreviation") or known.get("short_name") or "?"


def _label(t, row):
    """Return a row's short label from the team's "members", or None when it is not one of them.

    An MLS table is one conference: every club stays, labelled by its own name when it is not
    listed.
    """
    league, members = t["league"], t["members"]
    if "table" in t:
        return _label_by_id(t, row)
    if league == "MLS":
        name = str((row.get("team") or {}).get("name") or "?")
        return members.get(name, name)
    if league == "MLB":
        return members.get(str(row.get("name") or (row.get("team") or {}).get("name")))
    return members.get((row.get("team") or {}).get("abbreviation"))


def _groups(t, body):
    """Return a table answer's groups as (name, rows); [] when it is not a table.

    Of a table asked by league type only Regular Season groups count: preseason tables are
    never shown.
    """
    if not isinstance(body, dict):
        return []
    if by_league_id(t):
        found = [(g.get("name"), g.get("standings")) for g in body.get("groups") or []
                 if isinstance(g, dict)]
    else:
        found = [(g.get("leagueName") or g.get("abbreviation"), g.get("data"))
                 for g in body.get("data") or [] if isinstance(g, dict)
                 and str(g.get("seasonType") or "").lower() == "regular season"]
    groups = [(name, [r for r in rows if isinstance(r, dict)])
              for name, rows in found if isinstance(rows, list)]
    if t.get("tidy"):  # a team that is no block counts as none
        groups = [(name, [r if isinstance(r.get("team"), dict) else dict(r, team={})
                          for r in rows]) for name, rows in groups]
    return groups


def _holding(t, body):
    """Return the groups of a table answer that hold the team, as (name, rows)."""
    return [(name, rows) for name, rows in _groups(t, body) if any(_is_me(t, r) for r in rows)]


def division(t, body):
    """Return the team's division from a table answer.

    False when the answer is not a good one or the team has no division.
    Of the groups holding the team, the one with most games played. Rows in seed order.
    """
    if not isinstance(body, dict) or not t.get("division") or not t.get("members"):
        return False
    league = t["league"]
    mine = [rows for _, rows in _holding(t, body)]
    if not mine:
        return False
    rows = []
    for row in max(mine, key=lambda group: _played(t, group)):
        label = _label(t, row)
        if label is None:
            continue
        st = _stats(row)
        seed = _int(row.get("position") if league == "MLS"
                    else _first(st, "playoff seed", "position", "seed"))
        rows.append({
            "team": label,
            "me": _is_me(t, row),
            "record": _record(league, row, st),
            "seed": seed if seed is not None else 99,
            "gb": "" if league == "MLS" else str(_first(st, "games behind", "games back", "gb")
                                                 or ""),
        })
    rows.sort(key=lambda r: r["seed"])
    return {"name": t["division"], "rows": rows}


# ---------------------------------------------------------------------------------------------
# The teams picked at setup: the whole table is saved, and each team's part cut from it
# ---------------------------------------------------------------------------------------------


def _group_record(row):
    """Return a conference or league row's record: wins-draws-losses, else wins-losses."""
    total = row.get("total")
    if isinstance(total, dict):
        return _wins_draws_losses(total)
    return f"{_int(row.get('wins'))}-{_int(row.get('loses'))}"


def _group_name(t, name):
    """Return a group's name without the league's own words before it, else the league's name."""
    text = re.split(r" - |, ", card_text(name, 120))[-1].strip()
    return text[:80] or t["league_name"]


def _whole_table(t, body):
    """Return the team's conference or league table: rows by place, seed its place; else None.

    A conference is the smallest group holding the team, never the group of all teams; a
    league is the largest.
    """
    mine = _holding(t, body)
    if not mine:
        return None
    pick = min if t["table"] == "conference" else max
    name, rows = pick(mine, key=lambda m: len(m[1]))
    order = sorted(enumerate(rows), key=lambda p: (_int(p[1].get("position")) or 10 ** 6, p[0]))
    out = []
    for seed, (_, row) in enumerate(order, 1):
        them = row.get("team") or {}
        out.append({
            "team": card_name(them.get("abbreviation") or them.get("name")) or "?",
            "me": _is_me(t, row),
            "record": _group_record(row),
            "seed": seed,
            "gb": "",
        })
    return {"name": _group_name(t, name), "rows": out}


def _without_logos(value):
    """Return a table answer without its logos, in the shape the service sent."""
    if isinstance(value, dict):
        return {k: _without_logos(v) for k, v in value.items() if k != "logo"}
    if isinstance(value, list):
        return [_without_logos(v) for v in value]
    return value


# ---------------------------------------------------------------------------------------------
# What services/sports.py asks for
# ---------------------------------------------------------------------------------------------


def wanted(t):
    """Tell whether there is a table to draw for a team; without one, nothing is asked."""
    return t.get("table") in ("conference", "league") or bool(
        t.get("division") and t.get("members"))


def table(t, body):
    """Return the team's standings from a table answer; None or False when it has none."""
    if "table" not in t:
        return division(t, body)
    if t["table"] != "division":
        return _whole_table(t, body)
    found = division(t, body)
    if not found:
        return None
    rows = [dict(r, team=card_text(r["team"], 12), record=card_text(r["record"], 20),
                 gb=card_text(r["gb"], 10)) for r in found["rows"]]
    return {"name": card_text(found["name"], 80), "rows": rows}


def to_save(t, body):
    """Return what is saved of a table answer, or None when it is not a good one.

    The team's own table; for a team picked at setup the whole answer, which its league's
    other teams and setup read too.
    """
    if "table" in t:
        good = any(rows for _, rows in _groups(t, body))
        return {"body": _without_logos(body)} if good else None
    found = table(t, body)
    return {"division": found} if found else None


def shown(t, entry):
    """Return the team's standings from a saved table, or None."""
    return table(t, entry.get("body")) if "table" in t else entry.get("division")
