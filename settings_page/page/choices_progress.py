"""The progress file and the typed questions' hand-over (R-INS-57).

save_progress keeps the page's choices so far in the data folder; when the page closed twice,
the typed questions read them back (typed_defaults) and carry what no question asks into the
settings (apply_page_picks, keep_page_backdrops).
"""

import json
import os

import first_run

from .choices_catalog import (
    AI_KEY_NAMES,
    BY_ID,
    NAME_MAX,
    NODE_GROUP,
    PROGRESS_FILE,
    SECTIONS,
    typed_questions,
)
from .choices_check import OWN_PARTS, own_key, ticked_nodes, to_answers, validate
from .choices_media import apply_titles, keep_backdrops, keep_icon, keep_photo
from .choices_saved import keep_own, own_label
from .choices_text import holds_key, plain_text
from .choices_words import apply_menu_places, apply_node_words


def save_progress(folder, choices):
    """Keep the choices so far in the data folder; raises ValueError when a key is in them.

    A voice recording and its words are never kept here: a "voice" block is left out.
    """
    if not isinstance(choices, dict):
        raise ValueError("the progress must be a block of choices")
    choices = {k: v for k, v in choices.items() if k != "voice"}
    if holds_key(choices):
        raise ValueError("keys are never kept in the saved progress")
    if folder is None:  # the owner's Settings writes only at Finish: nothing is kept
        return None
    path = os.path.join(os.path.abspath(folder), "data", PROGRESS_FILE)
    first_run.write_json(path, choices)
    return path


# The typed question that switches each group on or off by name. As on the page, a no turns its
# group off (also one an earlier copy had on); a yes to a group the page had no node of shows
# all its nodes. local_digest is asked by no question: it follows the page's ticks.
_GROUP_QUESTIONS = dict({"system": "system_wanted", "google": "google_wanted",
                         "sports": "sports_wanted", "cinema": "cinema_wanted"},
                        **{g: q for q, g in first_run.WANTED_GROUPS.items()})

_CINEMA_ANSWERS = (("cinema_mode", "mode"), ("cinema_name", "theater_name"),
                   ("cinema_theater_url", "theater_url"), ("cinema_theaters", "theaters"),
                   ("cinema_coming_soon_url", "coming_soon_url"))


FILMS_LOST = ("What you changed in films and local news was not kept. Change it again in "
              "Settings.")


def _refused_own(raw, clean):
    """Return {key: "Name (Section)"}: the links the page held that the check did not take."""
    taken = {own_key(head + s[field], x["name"], x["url"])
             for part, field, head in OWN_PARTS for s in clean[part] for x in s["own_nodes"]}
    out = {}
    for part, field, head in OWN_PARTS:
        for section in raw.get(part) if isinstance(raw.get(part), list) else []:
            where = section.get(field) if isinstance(section, dict) else None
            label = own_label(where, clean["place"]["name"])
            links = section.get("own_nodes") if isinstance(where, str) else None
            if not isinstance(links, list) or not (head or where in BY_ID):
                continue
            for link in links:
                if isinstance(link, dict) and plain_text(link.get("name")):
                    key = own_key(head + where, link["name"], link.get("url"))
                    if key not in taken:
                        out[key] = f"{key[1][:NAME_MAX]} ({label})"
    return out


def typed_defaults(folder):
    r"""Return the page's unfinished choices as the typed questions' suggestions, or None.

    Read from the install's saved progress (data\setup-progress.json) after the page that
    opens after the install was closed twice. {"answers": {question id: the stored value Enter
    keeps}, "city", "cinema" (a cinema block or None), "keep" (what no typed question asks:
    nodes_on, own (the person's own links as keep_own takes them), own_refused, films_lost,
    ai_service, ai_services, calendar_mode), "backdrops", "backdrop_titles", "assistant_photo"
    ("new", "remove" or None: left as it is)}.
    None when there is no progress, it cannot be read, it holds anything shaped like a key,
    or it has no place (a page closed on its first step chose nothing). Problems of a page left
    halfway are not refused: what it holds is still the person's choices. Keys are never in it.
    """
    path = os.path.join(os.path.abspath(folder), "data", PROGRESS_FILE)
    try:
        with open(path, encoding="utf-8") as f:
            raw = json.load(f)
    except (OSError, ValueError):
        return None
    if not isinstance(raw, dict) or holds_key(raw):
        return None
    clean, _ = validate(raw)
    if not (clean.get("place") or {}).get("name"):
        return None
    said = to_answers(dict(clean, assistant_name=clean.get("assistant_name") or "-"))
    said.pop("assistant_name", None)  # Setup's window asked it; never asked again
    groups = {NODE_GROUP[n] for n in ticked_nodes(clean) if n in NODE_GROUP}
    for qid, group in first_run.WANTED_GROUPS.items():
        said[qid] = group in groups
    said["system_wanted"] = "system" in groups
    for qid, node in first_run.DRONE_QUESTIONS.items():  # each drone part is its own question
        said[qid] = node in ticked_nodes(clean)
    tools = clean.get("tools") or {}
    for qid, tool in (("calendar_wanted", "calendar"), ("tasks_wanted", "tasks"),
                      ("voice_wanted", "voice")):
        said[qid] = tools.get(tool) is True
    if clean.get("screens"):
        said["screens"] = clean["screens"]
    questions, answers = typed_questions(), {}
    for qid, value in said.items():
        q = questions.get(qid)
        if q is None or q["kind"] in ("secret", "keyfile", "voicefile"):
            continue
        try:
            checked = first_run.check(q, value)
        except first_run.BadAnswer:
            continue
        if checked is not None:
            answers[qid] = checked
    cinema = {key: answers[qid] for qid, key in _CINEMA_ANSWERS if qid in answers}
    whole = (cinema.get("mode") == "city" and isinstance(cinema.get("theaters"), list)
             and cinema["theaters"]) or (cinema.get("mode") == "single_theater"
                                         and cinema.get("theater_name"))
    if not whole:  # audit 1.0.4 finding 4: a half-checked block never replaces the saved one
        cinema = {}
    keep = {"nodes_on": ticked_nodes(clean),
            "own": {k: clean[k] for k in ("sections", "own_sections", "own_gone")},
            "own_refused": _refused_own(raw, clean),
            "films_lost": isinstance(raw.get("city_record"), dict) and bool(raw["city_record"]),
            "ai_service": clean.get("ai_service") if clean.get("ai_service") in AI_KEY_NAMES
            else None,
            "ai_services": list(clean.get("ai_services") or []),
            "calendar_mode": clean.get("calendar") or "no",
            "calendar_ticked": tools.get("calendar") is True}
    return {"answers": answers, "city": clean["place"]["name"],
            "cinema": cinema if cinema.get("mode") else None, "keep": keep,
            "backdrops": dict(clean.get("backdrops") or {}),
            "backdrop_titles": dict(clean.get("backdrop_titles") or {}),
            "assistant_photo": clean.get("assistant_photo"), "app_icon": clean.get("app_icon"),
            "node_words": dict(clean.get("node_words") or {}),
            "menu_places": dict(clean.get("menu_places") or {})}


def apply_page_picks(cfg, page, answered):
    """Carry into cfg what the page chose and no typed question asks (R-INS-57).

    After the typed answers are in cfg: each section group as the page would save it (a typed no
    turns it off, also one an earlier copy had on; a group asked by no question follows the
    page's ticks), the page's single nodes for each group on (a typed yes to a group with no
    node of it ticked on the page gives all its nodes), its own nodes and sections, the AI that
    answers first when it was not asked, every AI ticked, the calendar choice while Calendar is
    on and was ticked on the page, and the places set to plain. `answered`: this run's answers
    by question id. Returns the sentences about what was left or not kept (R-STP-49, R-STP-50).
    """
    keep = page["keep"]
    on = dict(cfg.get("features")) if isinstance(cfg.get("features"), dict) else {}
    page_groups = {NODE_GROUP[n] for n in keep["nodes_on"] if n in NODE_GROUP}
    whole = []
    for group in set(NODE_GROUP.values()):
        qid = _GROUP_QUESTIONS.get(group)
        if qid is None:
            on[group] = group in page_groups
        elif answered.get(qid) is False:
            on[group] = False
        elif answered.get(qid) is True and group not in page_groups:
            whole.append(group)
    cfg["features"] = on
    nodes = [n for n in keep["nodes_on"] if on.get(NODE_GROUP.get(n)) is True]
    nodes += [n["id"] for s in SECTIONS for n in s["nodes"]
              if n["group"] in whole and on.get(n["group"]) is True and n["id"] not in nodes]
    # Drone Ops & Editing: each part has its own typed question, and its answer wins over the
    # page's tick (a typed no to DRS Companion must never fetch it); the group follows the parts
    for qid, node in first_run.DRONE_QUESTIONS.items():
        if answered.get(qid) is False and node in nodes:
            nodes.remove(node)
        elif answered.get(qid) is True and node not in nodes:
            nodes.append(node)
    on[first_run.DRONE_GROUP] = any(n in nodes for n in first_run.DRONE_QUESTIONS.values())
    cfg["nodes_on"] = nodes
    words, fault = keep_own(cfg, keep["own"], keep["own_refused"])
    words += [fault] if fault else []
    words += [FILMS_LOST] if keep["films_lost"] else []
    if "ai_service" not in answered and keep["ai_service"]:
        cfg["ai_service"] = keep["ai_service"]
    first = cfg.get("ai_service")
    ais = [a for a in keep["ai_services"] if a in AI_KEY_NAMES]
    if first in AI_KEY_NAMES:
        ais = [first] + [a for a in ais if a != first]
    if ais:
        cfg["ai_services"] = ais
    calendar_on = isinstance(cfg.get("tools_on"), dict) and cfg["tools_on"].get("calendar")
    if calendar_on is not True:
        cfg["calendar_mode"] = "no"
    elif keep.get("calendar_ticked"):
        cfg["calendar_mode"] = keep["calendar_mode"]
    else:  # audit 1.0.4 finding 1: Calendar turned on by a typed yes, not on the page; the
        # choice is worked out from what is saved (_saved_calendar), never "no"
        cfg.pop("calendar_mode", None)
    plain = [k for k, v in page["backdrops"].items() if v == "plain"]
    if plain:  # a new file is recorded by the media step once its loop is made
        saved = cfg.get("backdrops") if isinstance(cfg.get("backdrops"), dict) else {}
        cfg["backdrops"] = dict(saved, **{k: {"kind": "plain"} for k in plain})
    apply_titles(cfg, page)
    apply_node_words(cfg, page)
    apply_menu_places(cfg, page)
    return words


def keep_page_backdrops(folder, page):
    """Confirm the files sent to the page for the places it set to a new one (R-INS-57).

    As a saved Finish does: a place set to new keeps the file that arrived (none arrived: the
    place stays as it was), plain drops what waited, and every file not kept is dropped. The
    assistant's photo is kept or removed first, as the page chose (audit 1.0.6, item 2).
    """
    try:  # before the backdrops, whose clean-up drops every upload not kept
        keep_photo(folder, page.get("assistant_photo"))
    except OSError:
        pass  # the photo stays as it was; Settings can pick it again
    try:  # R-INS-88: the icon picture the page chose; none or an unknown one leaves the file
        keep_icon(folder, page.get("app_icon"))
    except OSError:
        pass
    keep_backdrops(folder, page["backdrops"], page.get("backdrop_titles") or {})
