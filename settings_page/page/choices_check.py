"""How a sent choice set is checked, and the answers it gives first_run.py.

validate returns (clean, problems); to_answers turns the checked choices into first_run.py's
answers (question id to answer), keys never. Problems never hold a key.
"""

import re
import urllib.parse

import first_run

from .choices_catalog import (
    ACCOUNT_NODES,
    AI_KEY_NAMES,
    AI_SERVICES,
    APP_ICONS,
    BY_ID,
    CALENDAR_CHOICES,
    NAME_MAX,
    NODES_PER_SECTION,
    PHOTO_CHOICES,
    PLACE_TEXT_MAX,
    SECTION_NAME_MAX,
    SECTIONS,
    TOOL_IDS,
    URL_MAX,
    USAGE_NODES,
    current_node,
    typed_questions,
)
from .choices_computer import sent_screens
from .choices_media import check_backdrop_titles, check_backdrops
from .choices_text import KEY_LOOKS, clean_text, secret_names
from .choices_words import check_menu_places, check_node_words

# the answers the page's own ticks and place give; an answer sent under one of these is replaced
_DERIVED = ("assistant_name", "city", "latitude", "longitude", "timezone", "country",
            "country_code", "google_wanted", "sports_wanted", "cinema_wanted",
            "whatsapp_enabled", "ai_service", "system_wanted", "tasks_wanted",
            "calendar_wanted", "voice_wanted") + tuple(first_run.WANTED_GROUPS) + tuple(
                first_run.DRONE_QUESTIONS)

# the typed questions' tool questions: the page has its own ticks for them (tools_on)
_TYPED_TOOL_GATES = ("tasks_wanted", "calendar_wanted", "voice_wanted")

# the person's own links in a choice set: the list, the field that names each section in it, and
# what stands before that name where links are compared (own_key)
OWN_PARTS = (("sections", "id", ""), ("own_sections", "name", "own:"))

_WANTED_FLAGS = ("sports_wanted", "cinema_wanted", "exchange_wanted", "activities_wanted")


def web_page(raw):
    """Return an own node's web address as https://..., or None when it is not a web page."""
    if not isinstance(raw, str):
        return None
    text = first_run.no_hidden(raw).strip()
    if not text or len(text) > URL_MAX or re.search(r"[\s<>\"`]", text):
        return None  # the home page (services/own_links.py) leaves such an address out
    if not re.match(r"^[a-z][a-z0-9+.\-]*:", text, re.I):
        text = "https://" + text
    try:
        text = first_run.web_address(text)
        parts = urllib.parse.urlsplit(text)
    except ValueError:  # BadAnswer is one; the reader raises on a site such as "a[.example"
        return None
    if parts.scheme.lower() not in ("http", "https") or not parts.hostname or "@" in parts.netloc:
        return None
    return text


def own_key(place, name, url):
    """Return a link of the person's own as one that can be compared: (section, name, address).

    place: the section's id, or "own:" and the name of a section of the person's own. The page
    keeps 40 letters of a name, counted as JavaScript does; the address counts as a Save keeps it.
    """
    place, name, url = (first_run.no_hidden(x) if isinstance(x, str) else ""
                        for x in (place, name, url))
    name = name.strip().encode("utf-16-le", "surrogatepass")[:2 * NAME_MAX]
    name = name.decode("utf-16-le", "surrogatepass")
    return (" ".join(place.split()).casefold(), " ".join(name.split()),
            web_page(url) or url.strip())


def own_gone_keys(raw):
    """Return the keys of the links the person took away on the page (R-STP-49); never raises."""
    return [own_key(*x) for x in (raw if isinstance(raw, list) else [])
            if isinstance(x, list) and len(x) == 3 and all(isinstance(t, str) for t in x)]


def _own_nodes(raw, where, problems):
    if raw is None:
        return []
    if not isinstance(raw, list):
        problems.append(f"{where}: your own nodes must be a list.")
        return []
    out = []
    for entry in raw:
        if not isinstance(entry, dict):
            problems.append(f"{where}: each node of your own needs a name and a web address.")
            continue
        name = clean_text(entry.get("name"), NAME_MAX)
        url = web_page(entry.get("url"))
        if not name:
            problems.append(f"{where}: a node of your own needs a name of up to {NAME_MAX} "
                            "letters.")
        elif url is None:
            problems.append(f"{where}: {name} needs a web page address, such as "
                            "https://example.com.")
        else:
            out.append({"name": name, "url": url})
    return out


def _place(raw, problems):
    if not isinstance(raw, dict):
        problems.append("Your city is missing.")
        return {}
    place = {}
    for key in ("name", "region", "country"):
        value = clean_text(raw.get(key), PLACE_TEXT_MAX)
        if value is None:
            problems.append(f"Your city's {key} is too long.")
            value = ""
        place[key] = value
    if not place["name"]:
        problems.append("Your city is missing.")
    code = clean_text(raw.get("country_code"), 2)
    if code is None or (code and not re.fullmatch(r"[A-Za-z]{2}", code)):
        problems.append("The country code must be two letters.")
        code = ""
    place["country_code"] = code.upper()
    zone = clean_text(raw.get("timezone"), 64)
    if zone is None or (zone and not re.fullmatch(r"[A-Za-z0-9_+\-/]+", zone)):
        problems.append("The time zone must be written like America/Chicago.")
        zone = ""
    place["timezone"] = zone
    lat, lon = raw.get("latitude"), raw.get("longitude")
    if lat is None and lon is None:
        place["latitude"] = place["longitude"] = None
        if raw.get("position_out") is True:  # R-STP-52: the person emptied the box
            place["position_out"] = True
    else:
        lat, lon = first_run.finite_number(lat), first_run.finite_number(lon)
        if lat is None or lon is None or abs(lat) > 90 or abs(lon) > 180:
            problems.append("Your city's position is not a real one.")
            place["latitude"] = place["longitude"] = None
        else:
            place["latitude"], place["longitude"] = float(lat), float(lon)
    return place


def _sections(raw, problems):
    if raw is None:
        return []
    if not isinstance(raw, list):
        problems.append("The sections must be a list.")
        return []
    out, seen = [], set()
    for entry in raw:
        sid = entry.get("id") if isinstance(entry, dict) else None
        if not isinstance(sid, str) or sid not in BY_ID:
            problems.append("A section that is not on the list was sent.")
            continue
        section = BY_ID[sid]
        where = section["name"].replace("{C}", "Your city")
        if section["id"] in seen:
            problems.append(f"{where} was sent twice.")
            continue
        seen.add(section["id"])
        offered = [n["id"] for n in section["nodes"]]
        nodes = entry.get("nodes") or []
        if not isinstance(nodes, list):
            problems.append(f"{where}: the ticked nodes must be a list.")
            nodes = []
        ticked = []
        for node in map(current_node, nodes):
            if node not in offered:
                problems.append(f"{where}: one ticked node is not in this section.")
            elif node not in ticked:
                ticked.append(node)
        own = _own_nodes(entry.get("own_nodes"), where, problems)
        if len(ticked) + len(own) > NODES_PER_SECTION:
            problems.append(f"{where}: {NODES_PER_SECTION} nodes at most, your own included.")
        if "portfolio-status" in ticked:
            accounts = sum(1 for n in ACCOUNT_NODES if n in ticked)
            if accounts < len(ACCOUNT_NODES):
                problems.append("Stock Portfolio Status needs Webull Main and Webull Crypto "
                                "both ticked.")
        if ticked or own:
            out.append({"id": section["id"], "nodes": ticked, "own_nodes": own})
    return out


def _own_sections(raw, city, problems):
    if raw is None:
        return []
    if not isinstance(raw, list):
        problems.append("Your own sections must be a list.")
        return []
    taken = {"city", city.casefold()} if city else {"city", "your city"}
    for section in SECTIONS:
        taken |= {section["id"].casefold(), section["name"].casefold()}
    out = []
    for entry in raw:
        if not isinstance(entry, dict):
            problems.append("Each section of your own needs a name and its nodes.")
            continue
        name = clean_text(entry.get("name"), SECTION_NAME_MAX)
        if not name:
            problems.append(f"A section of your own needs a name of up to {SECTION_NAME_MAX} "
                            "letters.")
            continue
        if name.casefold() in taken:
            problems.append(f"{name}: that name is already a section. Pick another.")
            continue
        taken.add(name.casefold())
        own = _own_nodes(entry.get("own_nodes"), name, problems)
        if len(own) > NODES_PER_SECTION:
            problems.append(f"{name}: {NODES_PER_SECTION} nodes at most.")
        if own:
            out.append({"name": name, "own_nodes": own})
    return out


def _tools(raw, problems):
    raw = raw if isinstance(raw, dict) else {}
    tools = {}
    for tool in TOOL_IDS:
        value = raw.get(tool, False)
        if not isinstance(value, bool):
            problems.append(f"The {tool} tick must be on or off.")
            value = False
        tools[tool] = value
    return tools


def _answers(raw, problems):
    if raw is None:
        return {}
    if not isinstance(raw, dict):
        problems.append("The answers must be a block of question and answer.")
        return {}
    questions, secrets = typed_questions(), secret_names()
    out = {}
    for qid, value in raw.items():
        if qid in secrets:
            problems.append("A key was sent with the answers. Keys go only in their own boxes.")
            continue
        if qid in first_run.RETIRED_ANSWERS:
            continue  # no longer asked (an earlier page's progress): left unused, never saved
        q = questions.get(qid)
        if q is None:
            problems.append("An answer to a question Setup does not ask was sent.")
            continue
        if q.get("typed_only") or q["kind"] == "keyfile":
            problems.append(f"{q['prompt']}: this one is not answered on the page.")
            continue
        if qid in _DERIVED:
            continue  # the page's own place and ticks give it
        if isinstance(value, str) and KEY_LOOKS.match(value.strip()):
            # a key pasted into a text box would be written in plain text (audit finding 5)
            problems.append(f"{q['prompt']}: that looks like a key. Keys go only in their own "
                            "boxes.")
            continue
        try:
            checked = first_run.check(q, value)
        except first_run.BadAnswer as problem:
            problems.append(f"{q['prompt']}: {problem}")
            continue
        if checked is not None:
            out[qid] = value
    return out


def validate(choices):
    """Check the page's choices; return (clean, problems). Problems never hold a key."""
    problems = []
    if not isinstance(choices, dict):
        return {}, ["The choices could not be read."]
    name = clean_text(choices.get("assistant_name"), NAME_MAX)
    if not name:
        problems.append("The assistant's name is missing.")
    place = _place(choices.get("place"), problems)
    sections = _sections(choices.get("sections"), problems)
    own_sections = _own_sections(choices.get("own_sections"), place.get("name", ""), problems)
    tools = _tools(choices.get("tools"), problems)
    ai_service = choices.get("ai_service")
    if ai_service not in AI_KEY_NAMES:
        problems.append("Pick the AI that answers first.")
    ai_services = _ai_services(choices.get("ai_services"), ai_service, problems)
    ticked = ticked_nodes({"sections": sections})
    for node, ai in USAGE_NODES.items():  # Setup 1.1.2 (R3): refused like portfolio-status
        if node in ticked and ai not in ai_services:
            ai_name = next(a["name"] for a in AI_SERVICES if a["id"] == ai)
            problems.append(f"{ai_name} Usage needs {ai_name} ticked in Your AIs.")
    calendar = choices.get("calendar") or "no"
    if calendar not in CALENDAR_CHOICES:
        problems.append("Pick no calendar, read it, or read and add events.")
        calendar = "no"
    if not tools["calendar"]:
        calendar = "no"
    answers = _answers(choices.get("answers"), problems)
    if calendar == "add" and not answers.get("google_calendar_id"):
        problems.append("Adding events needs your calendar's name, written like an email "
                        "address.")
    screens = sent_screens(choices.get("screens"), problems)
    backdrops = check_backdrops(choices.get("backdrops"), sections, own_sections, problems,
                                tools, place.get("name", ""))
    titles = check_backdrop_titles(choices.get("backdrop_titles"), sections, own_sections,
                                   problems, tools)
    clean = {"assistant_name": name or "", "place": place, "sections": sections,
             "own_sections": own_sections, "tools": tools, "ai_service": ai_service,
             "ai_services": ai_services, "calendar": calendar, "answers": answers,
             "screens": screens, "backdrops": backdrops, "backdrop_titles": titles,
             "node_words": check_node_words(choices.get("node_words"), ticked, problems),
             "menu_places": check_menu_places(choices.get("menu_places"), sections, tools,
                                              problems),
             "own_gone": own_gone_keys(choices.get("own_gone"))}
    photo = choices.get("assistant_photo")  # R-INS-68: "new", "remove", or absent (kept)
    if photo in PHOTO_CHOICES:
        clean["assistant_photo"] = photo
    elif photo not in (None, "keep"):
        problems.append("The assistant's photo is kept, new or removed.")
    icon = choices.get("app_icon")  # R-INS-88: anything but a known pick is left out, not refused
    if isinstance(icon, str) and icon in APP_ICONS:
        clean["app_icon"] = icon
    return clean, problems


def _ai_services(raw, first, problems):
    """Return every AI the person ticked (one or more of AI_SERVICES); the first must be one.

    A page or progress from before 1.0.3 sends only ai_service: that one is the list.
    """
    if raw is None:
        return [first] if first in AI_KEY_NAMES else []
    ready = [a for a in raw if isinstance(a, str) and a in AI_KEY_NAMES] if isinstance(
        raw, list) else []
    if not ready or len(ready) != len(raw) or len(set(ready)) != len(ready):
        problems.append("Tick at least one AI, each one once.")
        return list(dict.fromkeys(ready))
    if first in AI_KEY_NAMES and first not in raw:
        problems.append("The AI that answers first must be one you ticked.")
    return list(raw)


def no_ai_key_words(ai_services):
    """Return the words for a Finish with no ticked AI's key (Setup 1.1.2, R1); page.js same.

    The ticked AIs are named in the catalog's order: "A", "A or B", "A, B or C".
    """
    names = [a["name"] for a in AI_SERVICES if a["id"] in (ai_services or ())]
    said = " or ".join(filter(None, [", ".join(names[:-1]), names[-1] if names else ""]))
    said = f" ({said})" if said else ""
    return (f"Type a key for at least one AI you ticked{said}, or use one saved before. "
            'Without a key the assistant stops at start with "No AI key yet".')


def ticked_nodes(clean):
    """Return the ids of every node ticked in the checked choices, section by section."""
    return [n for s in clean.get("sections", []) for n in s["nodes"]]


def to_answers(clean):
    """Turn checked choices into first_run.py answers (question id -> answer), keys never."""
    ticked = set(ticked_nodes(clean))
    place = clean.get("place") or {}
    answers = dict(clean.get("answers") or {})
    answers["assistant_name"] = clean["assistant_name"]
    if clean.get("ai_service") in AI_KEY_NAMES:
        answers["ai_service"] = clean["ai_service"]
    for qid, key in (("city", "name"), ("latitude", "latitude"), ("longitude", "longitude"),
                     ("timezone", "timezone"), ("country", "country"),
                     ("country_code", "country_code")):
        if place.get(key) not in (None, ""):
            answers[qid] = place[key]
    answers["google_wanted"] = "google-news" in ticked
    answers["sports_wanted"] = "sports-teams" in ticked
    answers["cinema_wanted"] = bool(ticked & {"in-theaters", "coming-soon"})
    answers["whatsapp_enabled"] = bool(clean.get("tools", {}).get("whatsapp"))
    if clean.get("calendar") != "add":
        answers.pop("google_calendar_id", None)
    questions = typed_questions()
    for qid in list(answers):
        q = questions[qid]
        when = q.get("when") or q.get("typed_when")
        if when in _TYPED_TOOL_GATES:
            continue  # the page's own tool ticks decide; its answers are kept as before
        if when == "cinema_chosen":
            when = "cinema_wanted"
        if when and answers.get(when) is not True:
            answers.pop(qid)  # first_run would not ask it either
    for flag in _WANTED_FLAGS:  # a wanted flag the person never answered stays unanswered
        if flag in answers and answers[flag] is None:
            answers.pop(flag)
    return answers
