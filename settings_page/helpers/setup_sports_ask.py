"""The typed team questions: one team in each picked league (R-VLC-07, R-VLC-17 to 19).

Also the match of a team an earlier setup saved to one of the listed teams, by its full name.
"""

import re
import unicodedata

from setup_basics import BadAnswer, check_number, show_value
from setup_sports_lists import (
    LEAGUE_BY_KEY,
    LEAGUES_MAX,
    SOURCE_MARK,
    TEAM_PROBLEMS,
    is_new_team,
    league_name,
    league_of,
    over_limits,
)


def _pick_numbers(raw, count):
    """Whole numbers from 1 to count, commas between, in the order typed (each once)."""
    out = []
    for part in str(raw).split(","):
        if not part.strip():
            continue
        number = check_number(part.strip(), 1, count, whole=True)
        if number not in out:
            out.append(number)
    return out


def _keep_teams(q, default, input_fn, print_fn):
    """Offer the teams saved before: True keeps them, False picks again, None skips."""
    names = show_value(default)
    while True:
        raw = input_fn(f"{q['prompt']} [keep the teams set before: {names}] "
                       "(Enter keeps them, 'new' picks again, or skip): ").strip().lower()
        if raw in ("", "skip", "new"):
            return {"": True, "new": False}.get(raw)
        print_fn("Please press Enter, or type new or skip.")


def _fewer_teams(q, default, over, input_fn, print_fn):
    """Let the person pick which saved teams to keep when they break R-VLC-07 (never cut).

    `over` holds the notices naming what is over. Enter cannot keep the list. Returns the kept
    teams, False to pick again, or None (skip: the saved list stays whole).
    """
    for line in over:
        print_fn(line)
    print_fn("No team is removed until you choose:")
    for num, team in enumerate(default, 1):
        print_fn(f"  {num}. {team.get('name', '')} ({league_name(team)})")
    while True:
        raw = input_fn(f"{q['prompt']}: the numbers of the teams to keep, one in each league "
                       f"and {LEAGUES_MAX} leagues at most (commas between), 'new' picks "
                       "again, or skip keeps them all for now: ").strip()
        if raw.lower() in ("skip", "new"):
            return None if raw.lower() == "skip" else False
        try:
            chosen = _pick_numbers(raw, len(default)) if raw else []
            if not chosen:
                raise BadAnswer("Please type the numbers of the teams to keep; Enter cannot "
                                "keep them all.")
            kept = [default[n - 1] for n in chosen]
            still = over_limits(kept)
            if still:
                raise BadAnswer(still[0] + " Untick more.")
            return kept
        except BadAnswer as problem:
            print_fn(str(problem))


def _choose_one(lg, listed, input_fn, print_fn):
    """List one league's teams and return the one picked, or None (R-VLC-07: one a league)."""
    print_fn(f"\n{lg['name']} teams:")
    for num, team in enumerate(listed, 1):
        abbr = f" ({team['abbreviation']})" if team.get("abbreviation") else ""
        print_fn(f"  {num}. {team['name']}{abbr}")
    while True:
        raw = input_fn(f"Your team in {lg['name']} (one number, or skip): ").strip()
        if raw.lower() in ("", "skip"):
            return None
        try:
            chosen = _pick_numbers(raw, len(listed))
            if len(chosen) != 1:
                raise BadAnswer("One team in each league: please type one number.")
            return listed[chosen[0] - 1]
        except BadAnswer as problem:
            print_fn(str(problem))


def _name_words(name):
    """Return a team name's words for matching: no accents, case or spacing, no " Women"."""
    text = " ".join(str(name or "").split())
    if text.endswith(" Women"):
        text = text[: -len(" Women")]
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c)).casefold()
    return re.findall(r"[a-z0-9]+", text)


_MATCH_STEPS = (
    lambda mine, theirs: theirs == mine,  # the same name
    # one name is the other with words added at the end ("Leeds United", "Leeds")
    lambda mine, theirs: theirs[:len(mine)] == mine or mine[:len(theirs)] == theirs,
    # or at the start ("AFC Bournemouth", "Bournemouth")
    lambda mine, theirs: theirs[-len(mine):] == mine or mine[-len(theirs):] == theirs,
)
# Only for the built-in leagues, whose teams are fixed and few to a city: a renamed team
_RENAMED_STEPS = (
    lambda mine, theirs: theirs[-1] == mine[-1],  # the same last word ("Oakland Athletics")
    lambda mine, theirs: theirs[0] == mine[0],  # the same place, renamed (Utah's hockey team)
)


def match_team(name, listed, renamed=False):
    """Match a team an earlier setup saved to one listed team by its full name (R-VLC-19).

    Each step is tried in turn; the first step with a hit decides, and only one clear match
    counts. `renamed` (the built-in leagues only) also tries the same last word, then the same
    first word. Returns the listed team, "two" when more than one could be it, or None.
    """
    mine = _name_words(name)
    words = [(t, _name_words(t.get("name"))) for t in listed if isinstance(t, dict)]
    words = [(t, w) for t, w in words if w]
    if not mine:
        return None
    for step in _MATCH_STEPS + (_RENAMED_STEPS if renamed else ()):
        hits = {str(t.get("id")): t for t, theirs in words if step(mine, theirs)}
        if len(hits) == 1:
            return next(iter(hits.values()))
        if hits:
            return "two"
    return None


def _new_team(key, team):
    """Return a listed team in the saved shape, the mark included."""
    lg = LEAGUE_BY_KEY[key]
    abbr = str(team.get("abbreviation") or "")[:8] if lg.get("builtin") else ""
    return {"name": " ".join(str(team["name"]).split()), "sport": lg["sport"],
            "league": lg["league"], "id": str(team["id"]), "abbreviation": abbr,
            SOURCE_MARK[0]: SOURCE_MARK[1]}


def _matched_teams(saved, lister, print_fn):
    """Return the saved teams with each earlier setup's team matched where it can be.

    A matched team comes back as a new one (with the mark); one not matched, one whose table
    could not be read (not checked yet) and one whose league is not on the list stay as they
    are, each said by name and league. A league's list is read once.
    """
    lists, out = {}, []
    for team in saved:
        lg = league_of(team)
        name = team.get("name", "")
        if lg is None:
            print_fn(f"{name} ({league_name(team)}): kept as it is.")
            out.append(team)
            continue
        if is_new_team(team):
            out.append(team)
            continue
        if lg["key"] not in lists:
            lists[lg["key"]] = lister(lg["key"])
        answer = lists[lg["key"]]
        if not answer.get("ok"):
            print_fn(f"{name} ({lg['name']}): not checked yet, so it is kept as it is. "
                     f"{answer.get('problem') or ''}".rstrip())
            out.append(team)
            continue
        hit = match_team(name, answer.get("teams") or [], renamed=bool(lg.get("builtin")))
        if isinstance(hit, dict):
            out.append(_new_team(lg["key"], hit))
            continue
        why = ("more than one team on the new list could be it" if hit == "two"
               else "not found on the new list")
        print_fn(f"{name} ({lg['name']}): {why}. Pick it again; it stays saved until you do.")
        out.append(team)
    return out


def ask_teams(q, default, league_keys, lister, input_fn, print_fn):
    """Offer one team in each picked league (R-VLC-07, R-VLC-17, R-VLC-18, R-VLC-19).

    `lister(key)` gives league_teams' answer for one league. Saved teams are matched first;
    Enter keeps them (matched ones saved as new), 'new' picks again, skip changes nothing. A
    saved list over the limits is never kept by Enter: the person picks which to keep.
    """
    print_fn(f"\n{q['why']}")
    saved = [t for t in default if isinstance(t, dict)] if isinstance(default, list) else []
    proposed = []
    if saved:
        proposed = _matched_teams(saved, lister, print_fn)
        over = over_limits(proposed)
        if over:
            kept = _fewer_teams(q, proposed, over, input_fn, print_fn)
        else:
            keep = _keep_teams(q, proposed, input_fn, print_fn)
            kept = False if keep is False else (proposed if keep else None)
        if kept is not False:
            return kept
    if not league_keys:
        print_fn("No league was picked, so there are no teams to choose from.")
        return None
    picked = []
    for key in league_keys[:LEAGUES_MAX]:
        lg = LEAGUE_BY_KEY[key]
        answer = lister(key)
        if not answer.get("ok") or not answer.get("teams"):
            print_fn(f"\n{lg['name']}: {answer.get('problem') or TEAM_PROBLEMS['empty']} "
                     "Run Setup again later, or add a team in Settings.")
            # a saved team of a league whose list cannot be shown is never dropped unseen
            held = [t for t in proposed if league_of(t) is lg]
            if len(held) > 1:  # which one to keep cannot be picked now: nothing changes
                print_fn(f"{len(held)} saved teams are in {lg['name']} and its list cannot be "
                         "shown now, so every saved team stays as it is.")
                return None
            for team in held:
                print_fn(f"{team.get('name', '')} ({lg['name']}) stays saved as it is.")
                picked.append(team)
            continue
        if answer.get("last_season"):
            print_fn(f"\n{lg['name']}: this season's table has no teams yet, so last season's "
                     "teams are listed.")
        team = _choose_one(lg, answer["teams"], input_fn, print_fn)
        if team:
            picked.append(_new_team(key, team))
    return picked or None
