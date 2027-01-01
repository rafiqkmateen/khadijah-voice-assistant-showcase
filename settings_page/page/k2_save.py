"""The Save of Khadijah 2's Settings page: only what the owner changed (CL-368, R-PRV-48).

save() is the page's Finish. It starts from Khadijah 2's saved data/config.json as it is and
writes only a shown box (SHOWN_SETTINGS) whose sent value differs from the saved one; every
other key sent (NEVER_SAVED, nodes, any unknown key) is ignored, not refused, so a page that
sends its whole state still saves (R-PRV-48 a, b). What changed about films and local news is
checked and laid in by city_record.py. A typed key is checked with its maker first
(the AI keys), then stored only under KEY_STORE, "Khadijah", the store Khadijah 2 reads; the
Google key file is stored in pieces the way util/config_loader.store_big_secret stores it, so
read_big_secret reads it back (R-PRV-48 d). Only when every key is stored is data/config.json
written, once, whole (a temp file swapped in), and only when something in it changed; a
refused key leaves it as it was and a problem names the key, never its value (R-PRV-48 g). A
pick ("new") becomes a loop in Khadijah 2's home-media, recorded in its nested shape
{"backdrops": {place: {light: {...}}}}, never flat and never "plain" (R-PRV-47 a); a typed
"Name shown over" name goes beside the two lights as "title" (R-PRV-50). A voice recording is
written only when one was sent (R-PRV-48 f). Nothing is installed and no program is started
but FFmpeg for a picked file's loop (R-PRV-48 e). data/key-store-name.txt is never written.
The saved "template" switch stays as it was found: the Save neither sets nor removes it
(NEVER_SAVED; services/city_template.py shows a setup's picks only while it is true). In a copy
made by Setup the ticks the owner changed on "What it does" come beside the settings, as
"node_ticks" and "tool_ticks" {id: true or false}, and only those are changed (R-PRV-98).
"""

import ast
import copy
import json
import os
import re
import tempfile
import urllib.parse
from functools import partial

import personal_path

from . import choices, city_record, k2_media, k2_page
from .choices_catalog import TOOL_IDS, current_node
from .choices_check import own_gone_keys, web_page
from .choices_saved import keep_own, own_label, saved_sections

# the one shared key store: Khadijah and Khadijah 2 read the same keys
KEY_STORE = personal_path.key_service(personal_path.key_store_name(personal_path.PROGRAM_ROOT))
# The key boxes shown (R-PRV-47 c, R-PRV-49): every key util/config_loader.py loads that the
# page has a box for, in the public page's order. Not shown: Muse's meta_api_key (loaded since
# the separation fixes; no box here yet), the calendar links and the sports key (R-PRV-49: they
# may return once a reader is shown)
KEY_FIELDS = (
    ("anthropic_api_key", "Claude (Anthropic) key"),
    ("gemini_api_key", "Gemini key"),
    ("openai_api_key", "OpenAI key (for ChatGPT)"),
    ("xai_api_key", "xAI key (for Grok)"),
    ("deepseek_api_key", "DeepSeek key"),
    ("tavily_api_key", "Tavily key (web searches)"),
    ("elevenlabs_api_key", "ElevenLabs key (spare voice)"),
    ("google_service_account", "Google service-account key file's text"),
    ("webull_app_key", "Webull app key"),
    ("webull_app_secret", "Webull app secret"),
)
KEY_NAMES = tuple(name for name, _ in KEY_FIELDS)
KEY_FILE_NAME = "google_service_account"  # held in pieces (util/config_loader.BIG_SECRETS)
KEY_FILE_QUESTION = "google_key_file"  # the public page sends the key file under this name
KEY_TEXT_MAX = 4000
KEY_FILE_MAX = 20000
# "Which one answers first?": every AI with a key box here (not Muse yet, R-PRV-49)
AI_SERVICES = tuple({"id": a["id"], "name": a["name"]} for a in choices.AI_SERVICES
                    if a["id"] != "muse")
AI_IDS = tuple(a["id"] for a in AI_SERVICES)
AI_OF_KEY = {choices.AI_KEY_NAMES[a]: a for a in AI_IDS}
# The settings boxes shown and saved (R-PRV-49 "works in Khadijah 2"); each has a reader in
# Khadijah 2's code (no test of this app checks that; the private installer's own did)
SHOWN_SETTINGS = ("user_name", "user_units", "user_languages", "user_address",
                  "extra_wake_words", "name_spellings", "obsidian_inbox_path", "timezone",
                  "whatsapp_enabled", "whatsapp_briefing_number", "voice_engine",
                  "elevenlabs_voice_id", "google_calendar_id", "ai_service", "assistant_name",
                  "utility_alerts_url")
# Never taken from "settings" (R-PRV-48 a, b and R-PRV-49's "does nothing" boxes); the changed
# ticks come in their own way (_node_ticks, _tool_ticks)
NEVER_SAVED = ("template", "features", "nodes_on", "tools_on", "own_nodes", "own_sections",
               "calendar_mode", "ai_services", "time_style", "screens", "location", "cinema",
               "local_rss", "local_sources", "activities_source", "sports_leagues",
               "sports_teams", "exchange_rate", "github_url", "assistant_photo", "nodes",
               "backdrops", "city", "latitude", "longitude", "screen_words")
UNITS = ("imperial", "metric")
VOICE_ENGINES = {"omni": "omni", "local": "omni", "elevenlabs": "elevenlabs"}
TEXT_MAX = 300
LIST_MAX = 40
LIGHT_CHOICES = ("new", "keep")
NOT_WRITTEN = "The settings could not be written"  # no name saved


def hers(folder, plain, named):
    """`named` with her saved name in {name}, or `plain` when no name is saved."""
    name = k2_page.saved_name(folder)
    return named.format(name=name) if name else plain


def _not_written(folder, problem, log):
    """Return the words for settings that could not be written; the fault's name is logged."""
    if log:
        log(f"the settings could not be written ({type(problem).__name__})")
    return hers(folder, NOT_WRITTEN, "{name}'s settings could not be written") + "."


_SECRET_NAME = re.compile(r"(api_key|app_key|app_secret|secret|token|password)$", re.I)
# The builder's rules for Khadijah 2's settings (scripts/python/make_private_addon.py, k2_config),
# used when Khadijah 2 has no saved settings and hers are copied (_start). Copied, because the
# builder is not laid in Khadijah 2; no test of this app checks they stay the builder's.
OFF_SETTINGS = {"whatsapp_enabled": False}  # R-PRV-56: no phone pairing at the first start
SECRET_NAMES = ("google_calendar_urls", "broker_keys", "google_service_account")  # R-PRV-61
LOADER = os.path.join("util", "config_loader.py")
# Never shown in a line under a place: control, zero-width and direction marks, and <>"`
_UNSHOWN = re.compile("[\x00-\x1f\x7f​-‏‪-‮⁦-⁩<>\"`]")
LOADER_LISTS = ("SECRET_KEYS", "SECRET_LISTS", "BIG_SECRETS")
DROPPED_SETTINGS = ("template", "backdrops")  # R-PRV-15, R-PRV-17
_KEY_SHAPE = re.compile(r"(?<![A-Za-z0-9])(sk-ant-|sk-|sk_|AIza|tvly-|xai-|ghp_)"
                        r"[A-Za-z0-9_\-]{12,}|LLM_\d{6,}_\S{8,}")
_SKIP = object()


def holds_key(name, value):
    """Tell whether a setting is a key by its name or carries text shaped like one."""
    if _SECRET_NAME.search(str(name)):
        return True
    try:
        text = json.dumps(value, ensure_ascii=False)
    except (TypeError, ValueError):
        return True
    return bool(_KEY_SHAPE.search(text))


def picked_files(cfg):
    """Return the loop files the settings record for an owner's pick (name differs from file)."""
    files = set()
    for lights in (cfg.get("backdrops") or {}).values():
        for entry in (lights or {}).values():
            if not isinstance(entry, dict) or not entry.get("file"):
                continue
            if entry.get("name") != entry["file"]:
                files.add(entry["file"])
    return files


def key_saved(name):
    """Tell whether Khadijah's store holds a key by that name; the value is never kept."""
    try:
        import keyring

        return bool(keyring.get_password(KEY_STORE, name))
    except Exception:  # boundary: no store at all just means "not saved"
        return False


def read_key(name):
    """Return one key from Khadijah's store ("" when none); used only to name a still."""
    try:
        import keyring

        return keyring.get_password(KEY_STORE, name) or ""
    except Exception:  # boundary: a store that cannot be read gives no key
        return ""


CALENDAR_URLS = "google_calendar_urls"  # util/config_loader.SECRET_LISTS: one line of addresses
CALENDAR_PIECES_MAX = 50  # util/config_loader.LIST_PIECES_MAX
_FEED_ID = re.compile(r"/calendar/ical/([^/]+)/")  # services/google_calendar.feed_calendar_id


def calendar_address_saved():
    """Tell whether the store holds a calendar address events can be added to (yes or no only).

    Read as services/google_calendar.py reads it: the calendar id inside each address, and an id
    with a # (holidays, birthdays) is never written to. The address itself is never kept.
    """
    line, number = read_key(CALENDAR_URLS), 2
    while number <= CALENDAR_PIECES_MAX:  # a long line is saved in pieces: ".2", ".3" ...
        piece = read_key(f"{CALENDAR_URLS}.{number}")
        if not piece:
            break
        line, number = f"{line}, {piece}", number + 1
    for entry in line.replace(",", " ").split():
        found = _FEED_ID.search(entry.strip("\"'[]"))
        if found and "#" not in urllib.parse.unquote(found.group(1)):
            return True
    return False


def _put_back(done):
    """Put keys stored earlier in this Save back as they were; return the names not restored.

    done is a list of (name, old value); a Google key file (stored in pieces) is not restored.
    """
    import keyring

    stuck = []
    for name, old in reversed(done):
        if name == KEY_FILE_NAME:
            stuck.append(name)
            continue
        try:
            if old:
                keyring.set_password(KEY_STORE, name, old)
            else:
                keyring.delete_password(KEY_STORE, name)
        except Exception:  # boundary: a store that now refuses cannot be put back
            stuck.append(name)
    return stuck


def store_key(name, value):
    """Store one key under KEY_STORE; the Google key file in pieces, as config_loader does."""
    import keyring

    if name != KEY_FILE_NAME:
        keyring.set_password(KEY_STORE, name, value)
        return
    list_pieces = personal_path.load_util("assistant_list_pieces", "list_pieces.py")
    list_pieces.save_big(
        name,
        value,
        read=partial(keyring.get_password, KEY_STORE),
        write=partial(keyring.set_password, KEY_STORE),
        remove=partial(keyring.delete_password, KEY_STORE),
    )


def _inside(path, folder):
    """Tell whether path is folder or lies inside it (any spelling)."""
    if not folder:
        return False
    p = os.path.normcase(os.path.abspath(str(path))).rstrip("\\/")
    f = os.path.normcase(os.path.abspath(str(folder))).rstrip("\\/")
    return p == f or p.startswith(f + os.sep)


def _text(value, limit=TEXT_MAX):
    return choices.clean_text(value, limit)


def _words_list(value):
    """Return a list of short texts from a list or a comma-separated text; None when neither."""
    if isinstance(value, str):
        value = value.split(",")
    if not isinstance(value, list) or len(value) > LIST_MAX:
        return None
    out = []
    for item in value:
        text = _text(item, 80)
        if text is None:
            return None
        if text:
            out.append(text)
    return out


def _notes_folder(value, k2, her):
    """Return the to-do folder, moved inside Khadijah 2 when it names Khadijah's folder."""
    full = os.path.normpath(value)
    if not _inside(full, her):
        return value
    base = os.path.normpath(os.path.abspath(her)).rstrip("\\/")
    below = full[len(base):].lstrip("\\/")
    return os.path.join(k2, below) if below else k2


def clean_setting(name, value, problems, k2, her):
    """Return a shown box's value as it is saved, or _SKIP with a problem said."""
    if holds_key(name, value):
        problems.append(f"Settings: {name} looks like a key; keys go in the key boxes.")
        return _SKIP
    if name == "assistant_name":  # screenshot fix 9: an empty name keeps the saved one
        if value is None or (isinstance(value, str) and not value.strip()):
            return _SKIP
        text = _text(value, choices.NAME_MAX)
        if text and not _UNSHOWN.search(text):
            return text
        problems.append(f"Settings: the name must be plain words of up to {choices.NAME_MAX} "
                        "letters, so nothing was saved.")
        return _SKIP
    if name == "whatsapp_enabled":
        if isinstance(value, bool):
            return value
    elif name == "user_units":
        if isinstance(value, str) and value in UNITS:
            return value
    elif name == "voice_engine":
        if isinstance(value, str) and value in VOICE_ENGINES:
            return VOICE_ENGINES[value]
    elif name == "ai_service":
        if isinstance(value, str) and value in AI_IDS:
            return value
    elif name in ("extra_wake_words", "name_spellings"):
        words = _words_list(value)
        if words is not None:
            return words
    elif name == "user_languages":
        words = _words_list(value)
        if words is not None:
            return ", ".join(words) if isinstance(value, str) else words
    elif name == "utility_alerts_url":
        text = _text(value, choices.URL_MAX)
        address = web_page(text) if text else text  # an emptied box takes the page out
        if address is not None:
            return address
        problems.append("Settings: the water, power and gas alert page is not a web address, so "
                        "nothing was saved.")
        return _SKIP
    else:
        text = _text(value)
        if text is not None:
            if name == "obsidian_inbox_path" and text:
                return _notes_folder(text, k2, her)
            return text
    problems.append(f"Settings: the {name} box could not be read, so nothing was saved.")
    return _SKIP


def _check_keys(keys, problems):
    """Return the typed keys to store {name: value}; a name with no box is a problem."""
    if keys is None:
        return {}
    if not isinstance(keys, dict):
        problems.append("The keys could not be read.")
        return {}
    out = {}
    for name, value in keys.items():
        if name == KEY_FILE_QUESTION:
            name = KEY_FILE_NAME
        if name not in KEY_NAMES:
            problems.append("A key was sent under a name this page has no box for, so nothing "
                            "was saved.")
            continue
        if value is None or (isinstance(value, str) and not value.strip()):
            continue  # left empty: Khadijah's saved key stays as it is
        limit = KEY_FILE_MAX if name == KEY_FILE_NAME else KEY_TEXT_MAX
        if not isinstance(value, str) or len(value) > limit:
            problems.append(f"The {name} text is too long or not text, so nothing was saved.")
            continue
        if name == KEY_FILE_NAME:
            try:
                info = json.loads(value)
            except ValueError:
                info = None
            if not isinstance(info, dict) or not info.get("client_email"):
                problems.append("The Google key file is not the one Google gives, so nothing "
                                "was saved.")
                continue
        out[name] = value.strip()
    return out


def _picks(raw, waiting, problems):
    """Return [(place, light)] picked as "new"; a pick whose file never arrived is a problem."""
    if raw is None:
        return []
    if not isinstance(raw, dict):
        problems.append("The backdrops must be a block of place, light and choice.")
        return []
    out = []
    for place, lights in raw.items():
        if place not in k2_page.PLACE_IDS:
            problems.append("A backdrop was sent for a place that is not on the page.")
            continue
        words = dict((s[0], s[1]) for s in k2_page.slots())[place]
        if not isinstance(lights, dict):
            problems.append(f"Backdrop for {words}: its day and night picks could not be read. "
                            "Pick them again.")
            continue
        for light, value in lights.items():
            if light not in k2_page.LIGHTS or value not in LIGHT_CHOICES:
                problems.append(f"Backdrop for {words}: each backdrop is kept or a new photo or "
                                "video, day or night.")
            elif value == "new" and (place, light) not in waiting:
                problems.append(f"Backdrop for {words} {light}: the photo or video did not "
                                "arrive. Pick it again.")
            elif value == "new":
                out.append((place, light))
    return out


def _sub_words(value):
    """Return a "Line under it" as plain text of at most k2_page.SUB_MAX letters ("" for none).

    Cleaned as the public page cleans a backdrop's name, only longer; a pasted key is refused.
    """
    value = _UNSHOWN.sub("", value)
    value = " ".join(value.split())[:k2_page.SUB_MAX].strip()
    return "" if choices.KEY_LOOKS.match(value) else value


def take_titles(raw, new, problems, key="title"):
    """Put each changed place line beside its place's lights.

    With key "title" the "Name shown over" name (R-PRV-50), with key "sub" the "Line under
    it" (R-PRV-66); "" takes the saved words away.
    """
    if raw is None:
        return
    what = "name" if key == "title" else "line under"
    if not isinstance(raw, dict):
        problems.append(f"The backdrop {what}s must be a block of place and words.")
        return
    for place, value in raw.items():
        if not isinstance(value, str):
            problems.append(f"A backdrop's {what} must be words.")
            continue
        if place not in k2_page.PLACE_IDS:
            continue  # a place no longer on the page: its words never stop a save
        words = choices.backdrop_title(value) if key == "title" else _sub_words(value)
        saved = new.get("backdrops") if isinstance(new.get("backdrops"), dict) else {}
        entry = saved.get(place) if isinstance(saved.get(place), dict) else None
        if words and (entry or {}).get(key) != words:
            entry = dict(entry or {}, **{key: words})
        elif not words and entry is not None and key in entry:
            entry = {k: v for k, v in entry.items() if k != key}
        else:
            continue
        new["backdrops"] = dict(saved, **{place: entry})


_NODE_ID = re.compile(r"[a-z0-9-]{1,60}")


def _node_words(raw, new, problems):
    """Keep each changed small word under a node in config.json "node_words" (R-PRV-71).

    Plain text of at most choices.NODE_WORD_MAX letters; "" takes the saved word away; a pasted
    key is never kept. A node id that is not [a-z0-9-] is left out quietly.
    """
    if raw is None:
        return
    if not isinstance(raw, dict):
        problems.append("The small words must be a block of node and word.")
        return
    words = dict(new.get("node_words") if isinstance(new.get("node_words"), dict) else {})
    before = dict(words)
    for node, value in raw.items():
        if not isinstance(value, str):
            problems.append("A small word must be words.")
            continue
        if not (isinstance(node, str) and _NODE_ID.fullmatch(node)):
            continue
        word = " ".join(_UNSHOWN.sub("", value).replace("&", "").split())
        word = word[:choices.NODE_WORD_MAX].strip()
        if (word and choices.KEY_LOOKS.match(word)) or (not word and value.strip()):
            continue  # a pasted key, or marks only: the saved word stays
        if word:
            words[node] = word
        else:
            words.pop(node, None)
    if words != before:
        if words:
            new["node_words"] = words
        else:
            new.pop("node_words", None)


def _menu_places(raw, new, problems):
    """Keep each changed side menu line in config.json "page_words" "menu_places" (fix 7).

    Keys and length are k2_page.menu_rules'; any other key is left out quietly. Cleaned
    as the small words are; "" takes the saved line away; a
    pasted key or marks only never replace it. Every other line and every other page word stays.
    """
    if raw is None:
        return
    if not isinstance(raw, dict):
        problems.append("The side menu lines must be a block of place and words.")
        return
    words = new.get("page_words") if isinstance(new.get("page_words"), dict) else {}
    menu = dict(words.get("menu_places") if isinstance(words.get("menu_places"), dict) else {})
    before = dict(menu)
    boxes, most = k2_page.menu_rules(new)
    keys = {key for key, _label in boxes}
    for key, value in raw.items():
        if not isinstance(value, str):
            problems.append("A side menu line must be words.")
            continue
        if key not in keys:
            continue
        line = " ".join(_UNSHOWN.sub("", value).replace("&", "").split())
        line = line[:most].strip()
        if (line and choices.KEY_LOOKS.match(line)) or (not line and value.strip()):
            continue  # a pasted key, or marks only: the saved line stays
        if line:
            menu[key] = line
        else:
            menu.pop(key, None)
    if menu != before:
        new["page_words"] = dict(words, menu_places=menu)


def _changed_ticks(raw, shown, what, problems):
    """Return the sent ticks that differ from the shown ones ({id: shown}), as {id: bool}.

    An id the page does not show is left out quietly; a tick that is not true or false is a
    problem.
    """
    if raw is None:
        return {}
    if not isinstance(raw, dict) or not all(isinstance(on, bool) for on in raw.values()):
        problems.append(f"The ticks of the {what} could not be read, so nothing was saved.")
        return {}
    return {name: on for name, on in raw.items() if name in shown and on is not shown[name]}


def _node_ticks(raw, new, problems, notes):
    """Put each changed node tick in "nodes_on" and turn a ticked node's group on (R-PRV-98).

    The saved list is changed in place, so an entry this page does not show stays; with none
    saved it starts from what is on and shown on Home now (k2_page.nodes_to_start), and
    System's switch goes on with it where it keeps a System node: with a list, Home shows that
    section only with its switch on. A
    group is never turned off here, and "nodes" is written only where it was never saved
    (R-PRV-48 a). A newly ticked node that would pass six in its section is a problem.
    """
    if not k2_page.made_by_setup(new):
        return
    ticked = k2_page.nodes_shown(new)
    groups = {node["id"]: node["group"] for s in choices.SECTIONS for node in s["nodes"]}
    changed = _changed_ticks(raw, {node: node in ticked for node in groups}, "nodes", problems)
    if not changed:
        return
    saved = new.get("nodes_on")
    first = not isinstance(saved, list)
    nodes = saved if isinstance(saved, list) else k2_page.nodes_to_start(new)
    if nodes is None:
        problems.append("Which nodes are on now could not be read from the program's own files, "
                        "so nothing was saved.")
        return
    nodes = [node for node in nodes if changed.get(_tick_id(node)) is not False]
    there = [_tick_id(node) for node in nodes]
    turned_on = [node for node, on in changed.items() if on]
    new["nodes_on"] = nodes + [node for node in turned_on if node not in there]
    groups_on = {groups[node]: True for node in turned_on}
    if first and any(groups.get(_tick_id(node)) == k2_page.ALWAYS_ON_HOME
                     for node in new["nodes_on"]):
        groups_on[k2_page.ALWAYS_ON_HOME] = True
    if groups_on:
        groups_now = new.get("features") if isinstance(new.get("features"), dict) else {}
        new["features"] = dict(groups_now, **groups_on)
    if not turned_on:
        return
    _room_for(turned_on, new, problems)
    if new.get("nodes") is None:
        new["nodes"] = True
    elif new["nodes"] is not True:
        notes.append("Every node is switched off in the settings file (\"nodes\"), so what you "
                     "ticked is saved but does not show yet.")


def _room_for(turned_on, new, problems):
    """Tell of each section a newly ticked node takes past six, own links counted (R-STP-35).

    A section already over six is left alone while nothing in it is newly ticked.
    """
    for section in saved_sections(new):
        count = len(section["nodes"]) + len(section["own_nodes"])
        if count > choices.NODES_PER_SECTION and set(turned_on) & set(section["nodes"]):
            problems.append(f"{own_label(section['id'])}: {choices.NODES_PER_SECTION} items at "
                            "most, links of your own included. Untick one there first; nothing "
                            "was saved.")


def _tick_id(entry):
    """Return a saved list's entry as the page names it; "" for one that is not a text."""
    return current_node(entry) if isinstance(entry, str) else ""


def _tool_ticks(raw, saved, new, problems):
    """Put each changed everyday tool in "tools_on" (R-PRV-98); the others stay as they were.

    WhatsApp comes as "whatsapp_enabled", the box at Connect, and its tick follows that one
    switch. With no ticks saved every tool is on (util/tool_ticks.py), so the others are written
    as on: a typed rerun of Setup counts a missing one as off. WhatsApp's is then left out while
    WhatsApp is off, or the setup page would take it for a wish to turn it on.
    """
    if not k2_page.made_by_setup(new):
        return
    shown = {tool: on for tool, on in k2_page.tools_shown(new).items() if tool != "whatsapp"}
    changed = _changed_ticks(raw, shown, "everyday tools", problems)
    was, now = (cfg.get("whatsapp_enabled") is True for cfg in (saved, new))
    if now is not was:
        changed["whatsapp"] = now
    if not changed:
        return
    ticks = new.get("tools_on")
    if not isinstance(ticks, dict):
        ticks = {tool: True for tool in TOOL_IDS if tool != "whatsapp" or was}
    new["tools_on"] = dict(ticks, **changed)


def record_light(new, place, light, entry):
    """Put `entry` in `new`'s backdrops under the place and the light (day or night)."""
    saved = new.get("backdrops") if isinstance(new.get("backdrops"), dict) else {}
    old = saved.get(place) if isinstance(saved.get(place), dict) else {}
    new["backdrops"] = dict(saved, **{place: dict(old, **{light: entry})})


def taken_names(cfg):
    """Return every loop file a slot's entry names now (a new loop never takes one)."""
    names = set()
    for lights in (cfg.get("backdrops") or {}).values() if isinstance(
            cfg.get("backdrops"), dict) else ():
        for item in lights.values() if isinstance(lights, dict) else ():
            if isinstance(item, dict) and isinstance(item.get("file"), str):
                names.add(item["file"])
    return names


def write_config(path, cfg):
    """Write the settings whole: a temp file beside them, then swapped in."""
    folder = os.path.dirname(path)
    os.makedirs(folder, exist_ok=True)
    fd, part = tempfile.mkstemp(prefix=".k2-settings-", suffix=".tmp", dir=folder)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)
        os.replace(part, path)
    except BaseException:
        try:
            os.remove(part)
        except OSError:
            pass
        raise


def _write_voice(folder, recording, words):
    """Write sample.wav and sample.txt together in Khadijah 2's voice folder."""
    voice_dir = os.path.join(folder, choices.VOICE_FOLDER)
    os.makedirs(voice_dir, exist_ok=True)
    pairs = (("sample.wav", recording), ("sample.txt", (words + "\n").encode("utf-8")))
    for name, data in pairs:
        with open(os.path.join(voice_dir, name + ".tmp"), "wb") as f:
            f.write(data)
    for name, _ in pairs:
        os.replace(os.path.join(voice_dir, name + ".tmp"), os.path.join(voice_dir, name))


def _loader_names(*folders):
    """Return the key names each folder's settings loader keeps (LOADER_LISTS), read as text.

    A loader that is missing or cannot be read gives none; SECRET_NAMES and the name pattern
    still hold then (R-PRV-61).
    """
    names = []
    for folder in folders:
        if not folder:
            continue
        try:
            with open(os.path.join(folder, LOADER), encoding="utf-8") as f:
                tree = ast.parse(f.read())
        except (OSError, SyntaxError, ValueError):
            continue
        for node in tree.body:
            if isinstance(node, ast.Assign) and len(node.targets) == 1:
                target, value = node.targets[0], node.value
            elif isinstance(node, ast.AnnAssign) and node.value is not None:
                target, value = node.target, node.value
            else:
                continue
            if getattr(target, "id", "") not in LOADER_LISTS:
                continue
            try:
                found = ast.literal_eval(value)
            except ValueError:
                continue
            if isinstance(found, (list, tuple)):
                names.extend(n for n in found if isinstance(n, str))
    return names


def _start(k2, her, settings, notes, problems):
    """Return Khadijah 2's saved settings to start from, or None with a problem said."""
    cfg = k2_page.read_json(personal_path.settings_path(k2))
    if isinstance(cfg, dict):
        return cfg
    if settings:
        problems.append("There are no saved settings to change here. Lay the add-on first.")
        return None
    hers = k2_page.read_json(personal_path.settings_path(her)) if her else None
    hers = hers if isinstance(hers, dict) else {}
    secrets = {n.lower() for n in (*SECRET_NAMES, *_loader_names(her, k2))}
    out = {k: v for k, v in hers.items()
           if k not in DROPPED_SETTINGS and not _SECRET_NAME.search(str(k))
           and str(k).lower() not in secrets}
    notes_path = out.get("obsidian_inbox_path")
    if isinstance(notes_path, str) and notes_path.strip():
        out["obsidian_inbox_path"] = _notes_folder(notes_path.strip(), k2, her)
    out.update(OFF_SETTINGS)  # the builder's rule: WhatsApp off (R-PRV-56)
    notes.append("There were no settings here yet, so the first assistant's were used.")
    return {}, out


def save(folder, picked, keys, *, khadijah_folder, voice=None, clips_dir="", settings=True,
         key_checker=None, media_runner=None, log=None):
    """Save what the owner changed in Khadijah 2; return {"ok", "saved", "problems", "notes"}.

    "saved" names the keys stored, never a value. Nothing is written when nothing changed.
    "not_saved" names the choices left out, a sentence each, while the rest is saved;
    "settings_saved" is true once the settings are written, also when the icon then fails;
    "files_saved" names what was written beside them, in files of their own: "icon", "voice".
    """
    reply = {"ok": False, "saved": [], "missing": [], "problems": [], "notes": [],
             "not_saved": [], "settings_saved": False, "files_saved": []}
    problems, notes = reply["problems"], reply["notes"]
    k2 = os.path.abspath(str(folder))
    her = os.path.abspath(str(khadijah_folder)) if khadijah_folder else ""
    if picked is None:
        picked = {}
    if not isinstance(picked, dict):
        problems.append("The choices could not be read.")
        return reply
    cfg_path = personal_path.settings_path(k2)
    start = _start(k2, her, settings, notes, problems)
    if start is None:
        return reply
    saved, new = (start if isinstance(start, tuple) else (start, copy.deepcopy(start)))
    sent = picked.get("settings")
    if sent is None:
        sent = {}
    if not isinstance(sent, dict):
        problems.append("The settings could not be read.")
        sent = {}
    for name, value in sent.items():
        if name not in SHOWN_SETTINGS:
            continue  # never saved, nodes, or a box nobody shows: ignored, not refused
        if name in saved and saved[name] == value:
            continue  # unchanged
        clean = clean_setting(name, value, problems, k2, her)
        if clean is not _SKIP and saved.get(name, _SKIP) != clean:
            new[name] = clean
    take_titles(picked.get("titles"), new, problems)
    take_titles(picked.get("subs"), new, problems, key="sub")
    _node_words(picked.get("words"), new, problems)
    _menu_places(picked.get("menus"), new, problems)
    gone = own_gone_keys(picked.get("own_gone"))  # first, so a removed link leaves room for a tick
    if gone and k2_page.made_by_setup(new):
        fault = keep_own(new, {"own_gone": gone}, log=log)[1]
        if fault:
            problems.append(fault)
    _node_ticks(picked.get("node_ticks"), new, problems, notes)
    _tool_ticks(picked.get("tool_ticks"), saved, new, problems)
    wrong, city_left, city = city_record.check(k2, picked.get("city_record"), new)
    problems += wrong
    reply["not_saved"] += city_left
    city_changed = city_record.lay_in(new, city)
    waiting = k2_media.waiting(k2)
    picks = _picks(picked.get("backdrops"), waiting, problems)
    engine = str(new.get("voice_engine") or "omni").strip().lower()
    recorded = (choices.check_voice(voice, {"answers": {"voice_engine": engine}}, problems)
                if voice is not None else None)
    typed = _check_keys(keys, problems)
    if problems:
        return reply
    for name, value in typed.items():  # the AI keys are checked with their makers first
        service = AI_OF_KEY.get(name)
        if not service or key_checker is None:
            continue
        try:
            result = key_checker(service, value)
        except Exception:  # boundary: a broken check is a key not checked, never a crash
            result = {"result": "not_checked"}
        if isinstance(result, dict) and result.get("result") == "rejected":
            problems.append(f"The {name} key was refused by its maker, so nothing was saved. "
                            + str(result.get("words") or ""))
            return reply
    done = []
    for name, value in typed.items():
        old = read_key(name)
        try:
            store_key(name, value)
        except Exception as exc:  # boundary: a store that refuses; the key is never shown
            problems.append(f"The {name} key could not be put in "
                            f"{hers(k2, 'the key store', '{name}\'s key store')} "
                            f"({type(exc).__name__}), so the settings were not saved.")
            if type(exc).__name__ == "EarlierLineLostError":  # loaded anew: known by its name
                problems.append(f"The {name} key saved before could not be put back whole. "
                                "Put it in again.")
                reply["key_lost"] = True  # the store is not as it was: the page's end says so
            stuck = _put_back(done)
            reply["saved"] = []
            if done and not stuck:
                problems.append("The keys stored before it were put back as they were.")
            elif stuck:
                problems.append("These keys were stored before it and stay stored: "
                                + ", ".join(stuck) + ".")
                reply["saved"] = stuck
            return reply
        done.append((name, old))
        reply["saved"].append(name)
    typed.clear()
    setting = k2_media.process_media.MEDIA_SETTING
    if not settings and clips_dir and os.path.isdir(clips_dir) and not new.get(setting):
        # the first setup plays the clips where they are: nothing is copied into home-media
        new[setting] = os.path.abspath(clips_dir)
        try:  # written now, so every loop step below reads and writes that folder
            write_config(cfg_path, new)
        except OSError as exc:
            problems.append(_not_written(k2, exc, log))
            return reply
    made = set()  # the loop files this Save made from the owner's picks
    used = []  # the picks they were made of
    if picks:
        ffmpeg = k2_media.find_ffmpeg(media_runner)
        if not ffmpeg:
            reply["not_saved"].append(
                "FFmpeg is not installed, so the picked backdrops wait for the next "
                "Save. Install it (winget install --source winget Gyan.FFmpeg), then save again.")
        taken = taken_names(saved)
        for place, light in picks if ffmpeg else ():
            entry = k2_media.make_loop(k2, waiting[(place, light)], taken, ffmpeg,
                                       runner=media_runner)
            if entry is None:
                reply["not_saved"].append(
                    f"The file for {place} {light} could not be made into a loop, "
                    "so that place keeps what it had.")
                continue
            taken.add(entry["file"])
            made.add(entry["file"])
            record_light(new, place, light, entry)
            used.append((place, light, waiting[(place, light)]["data"]))
    if not settings and clips_dir:
        gap = k2_page.clips_note(clips_dir)  # a missing folder or clip is said (R-PRV-40)
        if gap:
            notes.append(gap)
        # a loop made from the owner's pick keeps its file: the master clip of that name is not
        # copied over it (R-PRV-40, found by the ported tests 2026-12-11)
        # a pick saved by an earlier Finish (its name is the owner's file, not the master clip's
        # own) keeps its file too, on a second Finish or a rerun of setup
        kept = made | picked_files(new)
        there = set(k2_media.copy_final_clips(k2, clips_dir, notes, skip=kept))
        for place, _words, day, night in k2_page.slots():  # his master clip names (batch 6)
            for light, plan in (("day", day), ("night", night)):
                if plan in there and plan.startswith("backdrop-"):
                    entry = (new.get("backdrops") or {}).get(place, {}).get(light)
                    if not entry:
                        record_light(new, place, light, {"kind": "video", "name": plan,
                                                    "file": plan})
    if recorded:
        try:
            _write_voice(k2, *recorded)
            reply["files_saved"].append("voice")
        except OSError:
            problems.append(hers(k2, "The voice recording could not be saved.",
                                  "The voice recording could not be saved in {name}'s folder."))
    if city_changed or new != saved or not os.path.isfile(cfg_path):
        try:
            write_config(cfg_path, new)
            reply["settings_saved"] = True
        except OSError as exc:
            problems.append(_not_written(k2, exc, log))
        else:  # not before: a pick goes only once the settings name its loop
            for place, light, data in used:
                k2_media.drop(k2, place, light, made=data)
    k2_media.clear_left_overs(k2)
    # R-INS-88: the icon picture, in its own file and only when it changed (no file is the head)
    icon = picked.get("app_icon")
    if icon in choices.APP_ICONS and icon != (choices.saved_icon(k2) or "head"):
        try:
            choices.keep_icon(k2, icon)
            reply["files_saved"].append("icon")
        except OSError:
            problems.append("The icon you picked could not be kept. Pick it again.")
    reply["ok"] = not problems
    if log:
        log("the settings were saved" if reply["ok"] else "the save stopped")
    return reply
