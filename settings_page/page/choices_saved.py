"""What is saved, given back to the page as its starting state (Setup run again, R-INS-59).

Only non-secret choices are read, by name; nothing shaped like a key is ever handed to the page.
The person's own links are laid back into the settings here too (keep_own, R-STP-49): only what
they took away on the page goes, and every link the page could not show stays and is named.
"""

import os
import re
from collections import Counter

import first_run
import personal_path

from .choices_catalog import (
    AI_KEY_NAMES,
    BY_ID,
    CALENDAR_CHOICES,
    NAME_MAX,
    NODES_PER_SECTION,
    SCREEN_KEYS,
    SECTION_NAME_MAX,
    SECTIONS,
    SETTINGS_ANSWERS,
    SETTINGS_LISTS,
    TOOL_IDS,
    current_node,
)
from .choices_check import OWN_PARTS, own_key
from .choices_media import saved_icon
from .choices_text import clean_text, holds_key, plain_text


def saved_cinema(folder):
    """Return the saved cinema as {"mode", "name"} ("" for every cinema of the city), or None."""
    path = personal_path.settings_path(folder)
    try:
        cfg = first_run.load_json(path, {})
    except (OSError, ValueError):
        return None
    cinema = cfg.get("cinema") if isinstance(cfg, dict) else None
    if not isinstance(cinema, dict):
        return None
    if cinema.get("mode") == "city":
        return {"mode": "city", "name": ""}
    name = plain_text(cinema.get("theater_name"))
    return {"mode": "single_theater", "name": name[:60]} if name else None


_CLOCK_SHOWN = {"12": "12-hour", "24": "24-hour", "system": "computer"}

_VOICE_SHOWN = {"omni": "local", "local": "local", "elevenlabs": "elevenlabs"}


# ---- the person's own links (R-STP-49) ----------------------------------------------------------

# an address the page lists: its own look (static/page.js, okNode)
_LISTED = re.compile(r"https?://[^\s\ufeff]+\.[^\s\ufeff]+", re.I)
# a site without a dot, as in localhost: the server refuses it, so the page is not to list it
_NO_DOT = re.compile(r"https?://[^\s/?#@.]+\.?(?:[/?#]\S*)?", re.I)
# an address the home page opens (services/own_links.py)
_OPENED = re.compile(r"https?://[^\s/?#@]+(?:[/?#]\S*)?", re.I)

# what a Save says of the links it kept, by reason, in this order; each sentence says how to take
# them out: by hand in the file, or on the page once the page can show them
_OWN_WORDS = {
    "dot": "left as {they} {were}. {sites} no dot (as in localhost), so Settings cannot show "
           "{them}. To change or remove {them}, edit the settings file.",
    "address": "left as {they} {were}. Settings shows only addresses such as https://example.com. "
               "To change or remove {them}, edit the settings file.",
    "section": "left as {they} {were}. Settings cannot show {sections}. To change or remove "
               "{them}, edit the settings file.",
    "name": "left as {they} {were}. Without a usable name Settings cannot show {them}. To change "
            "or remove {them}, edit the settings file.",
    "page": "left as {they} {were}. The page did not show {them}. Open Settings again to change "
            "or remove {them}.",
    "held": "left as {they} {were} in the settings file. The address or the section's name cannot "
            "be used. Open Settings to put {them} right or remove {them}.",
    # "may": the home page leaves out a ticked item that lacks its key or program (unknown here)
    "room": "kept, but Settings has no room to show {them}, and the home page may have none: 6 "
            "items of a section, the ticked ones first. To see or remove {them}, first untick or "
            "remove something else in that section, press Save and open Settings again.",
    "home": "kept, but the home page may have no room to show {them}: 6 items of a section, the "
            "ticked ones first. If you do not see {them} there, take something else out of that "
            "section.",
    "lost": "not kept from the setup page, as another section has that name or the address cannot "
            "be used. Add {them} again in Settings.",
}
_ONE = {"they": "it", "them": "it", "were": "was", "sites": "Its site name has",
        "sections": "that section"}
_MORE = {"they": "they", "them": "them", "were": "were", "sites": "Their site names have",
         "sections": "those sections"}
_NAMED_MAX = 5  # links named in one sentence; the rest are counted
OWN_FAULT = ("Your own links: they could not be worked out because of a fault, so what you "
             "changed in them was not saved. The links saved before are as they were.")


def _link_of(entry):
    """Return (name, address) of a saved link as the page may be given them; None: not shown."""
    pair = [plain_text(entry.get(k)) for k in ("name", "url")]
    return [plain_text(first_run.no_hidden(x)) if x else None for x in pair]


def _why_not_shown(entry):
    """Tell why the page cannot show this saved link: "name", "dot", "address"; "": it can.

    The one test for the page's mark ("kept"), for the words of a Save and for believing that the
    person took a link away, so no Save promises a second look at a link the page never lists.
    """
    name, url = _link_of(entry)
    if not name:
        return "name"
    if url and _NO_DOT.fullmatch(url):
        return "dot"
    return "" if url and _LISTED.match(url) else "address"


def _section_fits(name):
    """Tell whether the page can show a section of the person's own with this saved name."""
    return bool(plain_text(name) and clean_text(name, SECTION_NAME_MAX) == name.strip()
                and len(name.strip().encode("utf-16-le", "surrogatepass")) // 2
                <= SECTION_NAME_MAX)


def _saved_own(raw):
    """Return a list's links for the page; "kept" marks one it leaves out and a Save keeps."""
    out = []
    for entry in raw if isinstance(raw, list) else []:
        if isinstance(entry, dict):
            name, url = _link_of(entry)
            if name and url:
                kept = {"kept": True} if _why_not_shown(entry) else {}
                out.append({"name": name, "url": url, **kept})
    return out


def _saved_own_sections(cfg):
    """Return the sections of the person's own for the page, marked as the links are."""
    raw = cfg.get("own_sections")
    return [{"name": o["name"].strip(), "own_nodes": _saved_own(o.get("nodes")),
             **({} if _section_fits(o["name"]) else {"kept": True})}
            for o in (raw if isinstance(raw, list) else [])
            if isinstance(o, dict) and plain_text(o.get("name"))]


def own_label(name, city=""):
    """Return a section's name for a sentence; never text shaped like a key."""
    if not isinstance(name, str):
        return "a section of your own"
    if name in BY_ID:
        name = BY_ID[name]["name"].replace("{C}", city or "Your city")
    shown = plain_text(" ".join(first_run.no_hidden(name).split()))
    return shown[:60] if shown else "a section of your own"


def own_words(told):
    """Return one sentence for each reason: told is {reason: ["Name (Section)", ...]}."""
    out = []
    for why, words in _OWN_WORDS.items():
        links = told.get(why) or []
        if not links:
            continue
        named, more = links[:_NAMED_MAX], len(links) - _NAMED_MAX
        named = named + [f"{more} more"] if more > 0 else named
        said = " and ".join(filter(None, [", ".join(named[:-1]), named[-1]]))
        out.append(f"{said}: {words.format(**(_MORE if len(links) > 1 else _ONE))}")
    return out


def _staying(entries, place, sent, gone):
    """Return the entries of one saved list that stay, each as [entry, whether it was sent].

    place: the list's key as own_key gives it; None for one the page cannot show, which stays
    whole. What was taken away goes first, so a section removed and made anew is a new one.
    """
    out = []
    for entry in entries:
        there = False
        if place is not None and isinstance(entry, dict) and not _why_not_shown(entry):
            key = own_key(place, *_link_of(entry))
            if gone[key]:
                gone[key] -= 1
                continue
            links = sent.get(place, [])
            at = next((i for i, x in enumerate(links)
                       if own_key(place, x["name"], x["url"]) == key), None)
            there = at is not None
            if there:
                links.pop(at)
        out.append([entry, there])
    return out


def _tell(told, rows, label, ticked, held, place, on_home):
    """Sort the links of one list by what a Save says of them, as the next look will show them."""
    room, listed, opened = max(0, NODES_PER_SECTION - ticked), 0, 0
    for entry, there in rows:
        if not isinstance(entry, dict) or not isinstance(entry.get("url"), str):
            continue  # no link: it stays without a word
        name, url = _link_of(entry)
        why = "section" if place is None else _why_not_shown(entry)
        if not why:
            key = own_key(place, name, url)
            why = "room" if listed >= room else "" if there else "held" if held[key] else "page"
            listed += 1
            held[key] -= bool(held[key]) and not there
        said = f"{name[:NAME_MAX] if name else 'A link'} ({label})"
        if why:
            told.setdefault(why, []).append(said)
        if on_home and name and url and _OPENED.fullmatch(url):
            if opened >= room and why != "room":
                told.setdefault("home", []).append(said)
            opened += 1


def _own_now(cfg, clean, held):
    """Work out both lists anew; return (own_nodes, own_sections, sentences). cfg is only read."""
    gone, held, told = Counter(clean.get("own_gone") or ()), Counter(held), {}
    made = {}  # the sections sent, by key: how each is called when it is a new one
    for part, field, head in OWN_PARTS:
        for section in clean.get(part) or []:
            if section["own_nodes"]:
                place = own_key(head + section[field], "", "")[0]
                made[place] = (section[field], list(section["own_nodes"]))
    sent = {place: links for place, (_, links) in made.items()}
    location = cfg.get("location") if isinstance(cfg.get("location"), dict) else {}
    city = plain_text(location.get("city"))
    ticked = {s["id"]: len(s["nodes"]) for s in saved_sections(cfg)}

    lists = []  # each saved list in its order: [place, id or None, the saved section, its rows]
    was_nodes, was_sections = cfg.get("own_nodes"), cfg.get("own_sections")
    for sid, entries in (was_nodes if isinstance(was_nodes, dict) else {}).items():
        place = sid if sid in BY_ID else None
        rows = _staying(entries, place, sent, gone) if isinstance(entries, list) else None
        if rows or not entries or rows is None:
            lists.append([place, sid, entries, rows])
    for section in was_sections if isinstance(was_sections, list) else []:
        entries = section.get("nodes") if isinstance(section, dict) else None
        rows, place = None, None
        if isinstance(entries, list):
            fits = _section_fits(section.get("name"))
            place = own_key("own:" + section["name"], "", "")[0] if fits else None
            rows = _staying(entries, place, sent, gone)
            if entries and not rows:
                continue  # emptied on the page
        lists.append([place, None, section, rows])

    for place, (name, links) in made.items():  # what the file does not have yet
        if not links:
            continue
        ready = name if place in BY_ID else None
        home = [x for x in lists if x[0] == place and x[3] is not None]
        if not home:
            lists = [x for x in lists if not (ready and x[1] == ready)]  # a value of no use there
            home = [[place, ready, {"name": name}, []]]
            lists += home
        home[-1][3].extend([link, True] for link in links)

    nodes, sections = {}, []
    for place, sid, saved, rows in lists:
        entries = None if rows is None else [entry for entry, _ in rows]
        if sid is not None:
            nodes[sid] = saved if rows is None else entries
            label = own_label(sid, city)
        else:
            sections.append(saved if rows is None else {**saved, "nodes": entries})
            label = own_label(saved.get("name") if isinstance(saved, dict) else None)
        # the home page has no section for an id it does not know, and shows any of one's own
        on_home = sid is None or place is not None
        _tell(told, rows or [], label, ticked.get(sid, 0), held, place, on_home)
    # a value of another shape, written by hand, stays too as long as nothing is put in its place
    return (nodes if nodes or isinstance(was_nodes, (dict, type(None))) else was_nodes,
            sections if sections or isinstance(was_sections, (list, type(None))) else was_sections,
            told, +held)


def keep_own(cfg, clean, held=None, log=None):
    """Lay the person's own links into cfg by the one rule (R-STP-49); return (words, fault).

    A link of the settings file goes only when `clean["own_gone"]` says that the person took it
    away on the page, and only when the page can show it at all; every other one stays, as it is
    written and where it stands. What the page sent and the file has not is put after them.
    words: a sentence for each reason why links stayed that the page did not hold, or are not on
    the home page. `held` ({key: "Name (Section)"}) is for the typed questions: the links the page
    held and the check refused. A fault never comes out of here, as half of a Save is written
    then: both lists stay as they were and `fault` says so; else it is "". `log(line)` is told
    its kind only: the text may hold an address.
    """
    try:
        nodes, sections, told, left = _own_now(cfg, clean, list(held or ()))
        lost = [held[key] for key in left]
        words = own_words({**told, "lost": lost})
    except Exception as problem:  # boundary: it must cost neither the links nor the Save
        if log:
            log(f"the person's own links could not be worked out ({type(problem).__name__})")
        return [], OWN_FAULT
    cfg["own_nodes"], cfg["own_sections"] = nodes, sections
    return words, ""


# ---- the rest of what is saved ------------------------------------------------------------------

def _saved_place(cfg):
    loc = cfg.get("location") if isinstance(cfg.get("location"), dict) else {}
    name = plain_text(loc.get("city"))
    if not name:
        return None
    place = {"name": name}
    for key, value in (("region", loc.get("region")), ("country", loc.get("country")),
                       ("country_code", loc.get("country_code")),
                       ("timezone", cfg.get("timezone"))):
        if plain_text(value):
            place[key] = value.strip()
    lat = first_run.finite_number(loc.get("latitude"))
    lon = first_run.finite_number(loc.get("longitude"))
    if lat is not None and lon is not None:
        place["latitude"], place["longitude"] = lat, lon
    return place


def _with_ticks(cfg):
    """Give a copy with no saved list of items the ones its group switches leave on.

    The rule of k2_page.nodes_shown. Without it the page starts with nothing ticked and a Save
    switches every section off.
    """
    on = cfg.get("features")
    if isinstance(cfg.get("nodes_on"), list) or cfg.get("nodes") is not True:
        return cfg
    if not isinstance(on, dict):
        return cfg
    import companion_setup  # beside personal_path, as in saved_config

    ticks = [n["id"] for s in SECTIONS for n in s["nodes"]
             if (on.get(n["group"]) is True or n["group"] == "system")  # Home always shows it
             and (n["id"] != companion_setup.NODE_ID or companion_setup.installed() is not None)
             and (not n["id"].endswith("-github") or cfg.get("github_url"))]
    return dict(cfg, nodes_on=ticks)


def saved_sections(cfg):
    """Return the saved ticks and own nodes, per section still offered."""
    node_section = {n["id"]: s["id"] for s in SECTIONS for n in s["nodes"]}
    ticked = {}
    for node in cfg.get("nodes_on") if isinstance(cfg.get("nodes_on"), list) else []:
        node = current_node(node)
        sid = node_section.get(node) if isinstance(node, str) else None
        if sid and node not in ticked.setdefault(sid, []):
            ticked[sid].append(node)
    own = cfg.get("own_nodes") if isinstance(cfg.get("own_nodes"), dict) else {}
    out = []
    for sid in list(ticked) + [s for s in own if s not in ticked]:
        if sid not in BY_ID:
            continue
        nodes, mine = ticked.get(sid, []), _saved_own(own.get(sid))
        if nodes or mine:
            out.append({"id": sid, "nodes": nodes, "own_nodes": mine})
    return out


def _saved_answers(cfg):
    """Return the saved non-secret answers the page asks, in the shape it sends them."""
    loc = cfg.get("location") if isinstance(cfg.get("location"), dict) else {}
    cinema = cfg.get("cinema") if isinstance(cfg.get("cinema"), dict) else {}
    a = {}
    for qid in ("user_name", "elevenlabs_voice_id", "google_calendar_id",
                "whatsapp_briefing_number", "github_url") + SETTINGS_ANSWERS:
        if plain_text(cfg.get(qid)):
            a[qid] = cfg[qid].strip()
    for qid in SETTINGS_LISTS:
        words = [x.strip() for x in cfg.get(qid) or [] if plain_text(x)]
        if words and isinstance(cfg.get(qid), list):
            a[qid] = words
    if cfg.get("user_units") in ("imperial", "metric"):
        a["user_units"] = cfg["user_units"]
    if str(cfg.get("time_style")) in _CLOCK_SHOWN:
        a["time_style"] = _CLOCK_SHOWN[str(cfg["time_style"])]
    langs = [x for x in cfg.get("user_languages") or [] if plain_text(x)]
    if langs and isinstance(cfg.get("user_languages"), list):
        a["user_languages"] = langs
    voice = _VOICE_SHOWN.get(str(cfg.get("voice_engine") or "").strip().lower())
    if voice:
        a["voice_engine"] = voice
    leagues = {lg["key"] for lg in first_run.SPORTS_LEAGUES}
    picked = [k for k in cfg.get("sports_leagues") or [] if k in leagues]
    if picked and isinstance(cfg.get("sports_leagues"), list):
        a["sports_leagues"] = picked
    if cinema.get("mode") == "city":
        a["cinema_mode"] = "city"
    elif plain_text(cinema.get("theater_name")):
        a["cinema_mode"] = "single_theater"
        a["cinema_name"] = cinema["theater_name"].strip()
        if plain_text(cinema.get("theater_url")):
            a["cinema_theater_url"] = cinema["theater_url"].strip()
    if plain_text(cinema.get("coming_soon_url")):
        a["cinema_coming_soon_url"] = cinema["coming_soon_url"].strip()
    if isinstance(cfg.get("exchange_rate"), bool):
        a["exchange_wanted"] = cfg["exchange_rate"]
        for qid in ("currency_base", "currency"):
            if plain_text(loc.get(qid)):
                a[qid] = loc[qid].strip()
    return a


def _saved_teams(cfg):
    """Return the saved teams in the page's own shape: {"key": league key, "t": the team}.

    Every saved team, also above the limits: a list saved under a higher limit is never cut
    here; the page says so and the person unticks (audit finding 1). The mark ("source")
    comes along (R-VLC-19), and a team whose league is no longer on the list is handed over,
    never skipped, under a key of its own words ("unlisted:<sport>/<league>"): no list key,
    so the page keeps it as it is, and two such leagues never count as one.
    """
    by_feed = {(lg["sport"], lg["league"]): lg["key"] for lg in first_run.SPORTS_LEAGUES}
    out = []
    for team in cfg.get("sports_teams") if isinstance(cfg.get("sports_teams"), list) else []:
        if not isinstance(team, dict):
            continue
        words = (team.get("sport"), team.get("league"))
        key = by_feed.get(words) or "unlisted:" + "/".join(str(w or "") for w in words)
        name, tid = plain_text(team.get("name")), plain_text(str(team.get("id") or ""))
        if name and tid:
            t = {k: team[k] for k in ("name", "sport", "league", "id", "abbreviation", "source")
                 if isinstance(team.get(k), str)}
            out.append({"key": key, "t": t})
    return out


def _saved_calendar(cfg, answers, key_saved):
    """Return the saved calendar choice: config.json's calendar_mode, else told from what is saved.

    An install saved before calendar_mode was written: a saved calendar name means "add";
    else this copy's own store holding the calendar's secret address (asked only whether it
    is there; its value is never kept or sent) means "read".
    """
    mode = cfg.get("calendar_mode")
    if mode in CALENDAR_CHOICES:
        return mode
    if answers.get("google_calendar_id"):
        return "add"
    try:
        held = bool((key_saved or first_run.secret_saved)("google_calendar_urls"))
    except Exception:  # boundary: a store that cannot be read counts as no calendar saved
        held = False
    return "read" if held else "no"


def saved_progress(folder, key_saved=None):
    """Return the saved config.json as the page's starting state, or None when none is saved.

    Used when Setup is run again with no progress file: the page then starts from what was
    saved, so Finish unchanged keeps it. Only non-secret choices are taken, by name; nothing
    shaped like a key is ever handed to the page. Sections no longer offered are left out.
    `key_saved(name)` tells whether this copy's store holds a key (default first_run's own).
    """
    path = personal_path.settings_path(folder)
    if not os.path.isfile(path):
        return None
    try:
        cfg = first_run.load_json(path, {})
    except (OSError, ValueError):
        return None
    if not isinstance(cfg, dict) or not cfg:
        return None
    answers = _saved_answers(cfg)
    voice = answers.get("voice_engine")
    calendar = _saved_calendar(cfg, answers, key_saved)
    if calendar != "add":
        answers.pop("google_calendar_id", None)
    tools = {"whatsapp": cfg.get("whatsapp_enabled") is True, "voice": bool(voice),
             "calendar": calendar != "no",
             "tasks": bool(plain_text(cfg.get("obsidian_inbox_path")))}
    saved_ticks = cfg.get("tools_on")
    if isinstance(saved_ticks, dict):  # saved since 1.0.3; without it (1.0.2) the old guess stays
        tools = {t: saved_ticks.get(t) is True if t in saved_ticks else tools[t]
                 for t in TOOL_IDS}
    state = {"place": _saved_place(cfg), "sections": saved_sections(_with_ticks(cfg)),
             "own_sections": _saved_own_sections(cfg),
             "tools": tools, "answers": answers,
             "calendar": calendar}
    if cfg.get("ai_service") in AI_KEY_NAMES:
        state["ai_service"] = cfg["ai_service"]
    saved_ais = cfg.get("ai_services") if isinstance(cfg.get("ai_services"), list) else []
    ais = list(dict.fromkeys(a for a in saved_ais if isinstance(a, str) and a in AI_KEY_NAMES))
    if state.get("ai_service") and state["ai_service"] not in ais:
        ais.insert(0, state["ai_service"])  # saved before 1.0.3: only the one that answers
    if ais:
        state["ai_services"] = ais
    teams = _saved_teams(cfg)
    if teams:
        state["page"] = {"ans": {"teams": teams}}
    icon = saved_icon(folder)  # R-INS-88: from its own file
    if icon:
        state["app_icon"] = icon
    if holds_key(state):  # belt and braces: nothing secret ever goes to the page
        return None
    return state


def saved_marks_state(folder, key_saved=None):
    """Return what this copy has saved, for the page's marks (R-INS-59), or None before a save.

    saved_progress (config.json in the page's shape), plus the saved assistant name and the
    saved screens (name, size, pixels), so the name box and each screen are marked too. Nothing
    shaped like a key is ever handed to the page.
    """
    state = saved_progress(folder, key_saved=key_saved)
    if state is None:
        return None
    try:
        cfg = first_run.load_json(personal_path.settings_path(folder), {})
    except (OSError, ValueError):
        cfg = {}
    name = plain_text(cfg.get("assistant_name"))
    if name:
        state["assistant_name"] = name
    screens = []
    for entry in cfg.get("screens") if isinstance(cfg.get("screens"), list) else []:
        if isinstance(entry, dict) and plain_text(entry.get("label")):
            screens.append({k: entry[k] for k in SCREEN_KEYS if k in entry
                            and not isinstance(entry[k], (dict, list))})
    if screens:
        state["screens"] = screens
    # 1.0.5: the newspapers and things-to-do page Finish saved, so their boxes show and are marked
    activities = cfg.get("activities_source")
    state["extras"] = {
        "papers": [plain_text(p["name"]) for p in first_run.papers_now(cfg)
                   if plain_text(p["name"])],
        "activities": (plain_text(activities.get("url")) or "")
        if isinstance(activities, dict) else "",
    }
    return None if holds_key(state) else state
