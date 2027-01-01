"""What Khadijah 2's Settings page shows beside the regular page's own catalog (CL-368).

Read only. catalog() gives the page its private pieces (R-PRV-47): the day and night slot of
every place with what each starts as (Khadijah 2's recorded loop, its own copy of a clip, or on
a first setup the master folder's final clip, R-PRV-29, R-PRV-40), the saved "Name shown over"
name of each place (R-PRV-50), the rows for Khadijah's own files (names only, R-PRV-32), the key
boxes Khadijah 2 reads with "Using Khadijah's saved key" where her store holds one (R-PRV-33),
and the settings boxes shown (R-PRV-49). It never reads the WhatsApp pairing folder or the
conf folder, never hands a key or anything shaped like one to the page, and writes nothing.
"""

import ast
import json
import os
import re

from . import choices, k2_save
from .choices_catalog import TOOL_IDS, current_node

# The master copy of the final 4K clips (R-PRV-40), only read: the first setup's starting picks
# used when no setting names one
MASTER_CLIPS = os.path.expanduser(r"~\Home media\Home clips")
CLIPS_SETTING = "master_clips_dir"
K2_MEDIA = "home-media"  # Khadijah 2's own loops and clips (process_media.MEDIA_DIR)
LIGHTS = ("day", "night")
SAME = "same"  # the night slot shows the day video (his order 2026-12-09: industry standard)
# The slot table of R-PRV-29 (requirements.md), 2026-12-10: place id, words, day, night. Separation
# batch 6: the plain names the setup page makes itself (backdrop-<place>-<light>.mp4) and the plain
# city words; the owner's own master clip names are saved in config.json "clip_slots" ({place:
# {"day", "night"}}) and the city place's words in "page_words" "city_section". slots() gives the
# table with them in place.
SLOTS = (
    ("home", "Home", "backdrop-home-day.mp4", "backdrop-home-night.mp4"),
    ("financial", "Financial Engines", "backdrop-financial-day.mp4",
     "backdrop-financial-night.mp4"),
    ("research", "Market Research", "backdrop-research-day.mp4", "backdrop-research-night.mp4"),
    ("system", "System Applications", "backdrop-system-day.mp4", "backdrop-system-night.mp4"),
    ("personal", "Personal Core", "backdrop-personal-day.mp4", "backdrop-personal-night.mp4"),
    ("claude", "AI", "backdrop-claude-day.mp4", "backdrop-claude-night.mp4"),
    ("google", "Google", "backdrop-google-day.mp4", "backdrop-google-night.mp4"),
    ("city", "City", "backdrop-city-day.mp4", "backdrop-city-night.mp4"),
    ("drone", "Drone Ops & Editing", "backdrop-drone-day.mp4", "backdrop-drone-night.mp4"),
    ("calendar", "Calendar", "backdrop-calendar-day.mp4", SAME),
    ("tasks", "Tasks", "backdrop-tasks-day.mp4", SAME),
    ("whatsapp", "WhatsApp", "backdrop-whatsapp-day.mp4", SAME),
)
PLACE_IDS = tuple(s[0] for s in SLOTS)
TOOL_PLACES = ("calendar", "tasks", "whatsapp")
# A final clip in the master folder, copied as it is into Khadijah 2's home-media (R-PRV-40)
FINAL_CLIP = re.compile(r"(c4k|backdrop)-[a-z0-9-]{1,60}\.mp4")
# The face film and the three tool stills Khadijah 2's screen loads from its media folder; a first
# setup copies them from the master folder with the final clips (matrix row 5, 2026-12-11)
FACE_AND_STILLS = ("khadijah_face.webm", "bg-calendar.jpg", "bg-tasks.jpg", "bg-whatsapp.jpg")
# A loop recorded in "backdrops" may have any plain video file name (same rule: util\home_media)
SAFE_CLIP = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,100}\.(?:mp4|webm)")
# Rows for what the public page never asked or could not carry (R-PRV-32): names only
ROWS = (
    ("contacts", "Contacts", ("data/wa-contacts.json", "data/wa-lang.json")),
    ("notes", "Notes", ("data/notes",)),
    ("pictures", "Pictures", ("frontend/backgrounds", "frontend/city/home/logos")),
    ("voice", "Voice", ("voice/personal-voice",)),
    ("sources", "Sources", ("sources",)),
)
ROW_ITEMS_MAX = 200
# the key boxes' words (screenshot fix 6, 2026-12-15): in the box, under it, and over them all
KEY_WARNING = "A key typed here replaces the saved one."  # no name saved


def key_warning(name):
    """Give the key boxes' warning, with her saved name when there is one."""
    return f"A key typed here replaces {name}'s saved key." if name else KEY_WARNING
KEY_SAVED = "Key saved"
KEY_NONE = "No key saved"
KEY_KEEP = "Leave empty to keep it."
KEY_SKIP = "Leave empty to skip it."


def read_json(path):
    """Return a JSON file's content, or None when it is missing or cannot be read."""
    try:
        with open(path, encoding="utf-8-sig") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def media_dir(folder):
    """Khadijah 2's home media folder: the live setting, else home-media (process_media)."""
    import process_media  # on the import path once the page server runs (as k2_media uses it)

    return process_media.media_folder(folder)


def master_clips():
    """Return the master folder of the final clips: this program's setting, else MASTER_CLIPS."""
    import personal_path  # as in saved_config

    cfg = read_json(personal_path.settings_path(personal_path.PROGRAM_ROOT))
    named = cfg.get(CLIPS_SETTING) if isinstance(cfg, dict) else None
    named = named.strip() if isinstance(named, str) else ""
    return named if os.path.isabs(named) else MASTER_CLIPS


def program_settings():
    """Return this program's own saved settings, {} when none.

    They are where "master_clips_dir" and "clip_slots" live.
    """
    try:
        import personal_path  # as in master_clips
    except ImportError:
        return {}
    cfg = read_json(personal_path.settings_path(personal_path.PROGRAM_ROOT))
    return cfg if isinstance(cfg, dict) else {}


def _one_line(value):
    return " ".join(value.split()) if isinstance(value, str) else ""


def slots():
    """Return SLOTS with this program's saved master clip names and city words in place.

    The names are "clip_slots" and the words "page_words" "city_section"; a blank or unsafe name
    keeps the plain one, a "same" night stays the day video.
    """
    cfg = program_settings()
    saved = cfg.get("clip_slots") if isinstance(cfg.get("clip_slots"), dict) else {}
    words = cfg.get("page_words") if isinstance(cfg.get("page_words"), dict) else {}
    city = _one_line(words.get("city_section"))
    out = []
    for place, name, day, night in SLOTS:
        mine = saved.get(place) if isinstance(saved.get(place), dict) else {}

        def pick(light, plan):
            file = _one_line(mine.get(light))
            return (file if plan != SAME and SAFE_CLIP.fullmatch(file) and ".." not in file
                    else plan)

        out.append((place, city if place == "city" and city else name, pick("day", day),
                    pick("night", night)))
    return tuple(out)


def saved_config(folder):
    """Return Khadijah 2's saved settings (a dict, {} when none can be read)."""
    import personal_path  # as process_media above

    cfg = read_json(personal_path.settings_path(folder))
    return cfg if isinstance(cfg, dict) else {}


def saved_name(folder):
    """Return the assistant's name Khadijah 2 has saved ("" when none), shown read only."""
    name = saved_config(folder).get("assistant_name")
    return " ".join(name.split())[:40] if isinstance(name, str) else ""


def _names(folder, limit=ROW_ITEMS_MAX):
    try:
        return sorted(n for n in os.listdir(folder) if not n.startswith("."))[:limit]
    except OSError:
        return []


def rows(her):
    """Return the rows for Khadijah's own files, each named from her folders (names only).

    With no folder named ("") every row is empty: nothing is read.
    """
    out = {}
    for row_id, words, places in ROWS:
        items = []
        for rel in places if her else ():
            path = os.path.join(str(her), *rel.split("/"))
            if rel == "data/wa-contacts.json":
                data = read_json(path)
                if isinstance(data, dict):
                    items += sorted(str(k) for k in data)[:ROW_ITEMS_MAX]
            elif rel.endswith(".json"):
                data = read_json(path)
                if isinstance(data, dict):
                    items.append(f"{len(data)} language choices")
            elif os.path.isdir(path):
                items += _names(path)
        out[row_id] = {"words": words, "items": items[:ROW_ITEMS_MAX], "count": len(items)}
    return out


def final_clips(clips_dir):
    """Return the final clips, face film and stills in the master folder by name (read only)."""
    if not clips_dir or not os.path.isdir(clips_dir):
        return []
    return [n for n in _names(clips_dir, limit=1000)
            if (FINAL_CLIP.fullmatch(n) or n in FACE_AND_STILLS)
            and os.path.isfile(os.path.join(clips_dir, n))]


def clips_note(clips_dir):
    """Return what to tell the owner about the master folder ("" when every clip is there)."""
    if not clips_dir or not os.path.isdir(clips_dir):
        return (f"The final clips folder was not found: {clips_dir or '(none named)'}. Nothing "
                "is copied, so the backdrops stay as they are.")
    missing = sorted({plan for _, _, day, night in slots() for plan in (day, night)
                      if plan != SAME and not os.path.isfile(os.path.join(clips_dir, plan))})
    if missing:
        return (f"These final clips were not found in {clips_dir}: {', '.join(missing)}. "
                "Their places stay as they are.")
    return ""


def recorded(cfg, folder):
    """Return Khadijah 2's recorded loops {place: {light: file}} whose file is in its media."""
    entry = cfg.get("backdrops") if isinstance(cfg.get("backdrops"), dict) else {}
    found = {}
    for place, lights in entry.items():
        if place not in PLACE_IDS or not isinstance(lights, dict):
            continue
        for light in LIGHTS:
            item = lights.get(light)
            name = item.get("file") if isinstance(item, dict) else None
            if (isinstance(name, str) and SAFE_CLIP.fullmatch(name) and ".." not in name
                    and os.path.isfile(os.path.join(media_dir(folder), name))):
                found.setdefault(place, {})[light] = name
    return found


TITLE_MAX = 60  # letters of a "Name shown over" name (the setup page's own limit)
SUB_MAX = 120  # letters of a "Line under it" (CL-372, R-PRV-66)


def _saved_words(cfg, key, most):
    entry = cfg.get("backdrops") if isinstance(cfg.get("backdrops"), dict) else {}
    out = {}
    for place in PLACE_IDS:
        words = entry.get(place).get(key) if isinstance(entry.get(place), dict) else None
        if isinstance(words, str) and words.strip():
            out[place] = " ".join(words.split())[:most]
    return out


def titles(cfg):
    """Return the saved "Name shown over" names {place: name} (R-PRV-50), non-blank only."""
    return _saved_words(cfg, "title", TITLE_MAX)


def subs(cfg):
    """Return the saved "Line under it" words {place: words} (R-PRV-66), non-blank only."""
    return _saved_words(cfg, "sub", SUB_MAX)


SCREEN_FILE = ("frontend", "city", "home", "app.js")  # its screen, with the words built in
VIEW_PLACES = {"cartagena": "city"}  # a screen view -> this page's place id, where they differ
_VIEW_AT = re.compile(r"\{ id: '([a-z]+)', group:")
_CAPTION = re.compile(r"""clip: '([a-z0-9-]+)', place: (['"])((?:\\.|(?!\2).)*)\2, """
                      r"""sub: (['"])((?:\\.|(?!\4).)*)\4""")


def _caption(view, clip, place, sub, cfg):
    """Return one clip's (name, line under) as the screen shows it.

    The plain words in its file, with the saved "page_words" caption and city section name over
    them (app.js does the same, separation batch 6).
    """
    words = (cfg.get("page_words")
             if isinstance(cfg, dict) and isinstance(cfg.get("page_words"), dict) else {})
    city = _one_line(words.get("city_section"))
    if view == "cartagena" and place == "City" and city:
        place = city
    captions = words.get("clip_captions") if isinstance(words.get("clip_captions"), dict) else {}
    saved = captions.get(clip) if isinstance(captions.get(clip), dict) else {}
    return (_one_line(saved.get("place")) or place, _one_line(saved.get("sub")) or sub)


def shown_words(folder, cfg=None):
    """Return {place: (day, night)}, each a (name, line under) the copy's screen shows now.

    Read from that copy's own screen file and its saved captions (cfg), so the page starts with
    its words; {} when the file cannot be read.
    """
    try:
        with open(os.path.join(str(folder), *SCREEN_FILE), encoding="utf-8") as f:
            text = f.read()
        text = text[text.index("const VIEWS"):text.index("const VIEW_OF ")]
    except (OSError, ValueError):
        return {}
    marks = list(_VIEW_AT.finditer(text))
    out = {}
    for mark, after in zip(marks, marks[1:] + [None]):
        part = text[mark.end():after.start() if after else len(text)]
        found = [_caption(mark[1], m[1], *(re.sub(r"\\(.)", r"\1", words)
                                           for words in (m[3], m[5])), cfg)
                 for m in _CAPTION.finditer(part)]
        if found:
            out[VIEW_PLACES.get(mark[1], mark[1])] = (found[0], found[-1])
    return out


NODE_FILE = ("frontend", "city", "home", "parts", "graph-nodes.js")  # its nodes, built in
_NODE = re.compile(r'\{ "id": "([a-z0-9-]+)", "label": "([^"]+)", "group": "([^"]*)"'
                   r'.*?"type": "([a-z]+)"')


def node_words(folder, cfg):
    """Return [{"id", "label", "word", "now"}]: each node's saved small word and its built-in one.

    Read from that copy's own node and screen files; [] when they cannot be read. The nodes
    shown as "to be updated" (type tbu) get no box.
    """
    try:
        with open(os.path.join(str(folder), *NODE_FILE), encoding="utf-8") as f:
            nodes = f.read()
        with open(os.path.join(str(folder), *SCREEN_FILE), encoding="utf-8") as f:
            screen = f.read()
        block = screen[screen.index("const TYPE_WORD = {"):]
        built = dict(re.findall(r"(\w+): '([^']*)'", block[:block.index("};")]))
    except (OSError, ValueError):
        return []
    saved = cfg.get("node_words") if isinstance(cfg.get("node_words"), dict) else {}
    # a node's name: the saved one in "page_words" "node_labels" (by node id) over the plain one,
    # as graph-nodes.js does for the menu and the card titles (separation fix 4); only read, never
    # saved here
    words = cfg.get("page_words") if isinstance(cfg.get("page_words"), dict) else {}
    names = words.get("node_labels") if isinstance(words.get("node_labels"), dict) else {}
    return [{"id": node, "label": _one_line(names.get(node)) or label,
             "word": str(saved.get(node) or "")[:choices.NODE_WORD_MAX],
             "now": built.get(kind, group)}
            for node, label, group, kind in _NODE.findall(nodes) if kind != "tbu"]


def _whose(name):
    """Return the saved name as an owner's word ("Zelda's"), "Its own" when none is saved."""
    return f"{name}'s" if name else "Its own"


def _slot(plan, folder, clips_dir, loops, settings, name=""):
    """Return one slot's start: {"kind", "file", "shown"} (never a path outside the names)."""
    if loops:
        return {"kind": "k2", "file": loops, "shown": f"{_whose(name)} loop {loops}"}
    if plan == SAME:
        return {"kind": SAME, "file": "", "shown": "The day video"}
    if settings:
        here = os.path.isfile(os.path.join(media_dir(folder), plan))
        return {"kind": "own" if here else "empty", "file": plan,
                "shown": f"{_whose(name)} clip {plan}" if here else f"Empty: {plan} is not there"}
    here = bool(clips_dir) and os.path.isfile(os.path.join(clips_dir, plan))
    return {"kind": "final" if here else "empty", "file": plan,
            "shown": f"Final clip {plan}" if here else f"Empty: the final clip {plan} was not "
                                                       "found"}


def places(folder, clips_dir="", settings=True, cfg=None):
    """Return every place's slots, saved words and the words shown now, in the slots' order."""
    cfg = saved_config(folder) if cfg is None else cfg
    loops, names, lines = recorded(cfg, folder), titles(cfg), subs(cfg)
    now, none = shown_words(folder, cfg), (("", ""), ("", ""))
    name = saved_name(folder)
    out = []
    for place, words, day, night in slots():
        (title_now, sub_now), (night_title, night_sub) = now.get(place, none)
        out.append({"id": place, "words": words, "title": names.get(place, ""),
                    "sub": lines.get(place, ""),
                    "title_now": title_now, "sub_now": sub_now,
                    "night_title": night_title, "night_sub": night_sub,
                    "tool": place in TOOL_PLACES,
                    "day": _slot(day, folder, clips_dir, loops.get(place, {}).get("day"),
                                 settings, name),
                    "night": _slot(night, folder, clips_dir,
                                   loops.get(place, {}).get("night"), settings, name)})
    return out


# The side menu's second line under each place (screenshot fix 7): config.json "page_words"
# "menu_places", keyed by the screen's view id, which is this page's place id except where
# VIEW_PLACES says otherwise (the city place is the view "cartagena")
MENU_KEY = {place: view for view, place in VIEW_PLACES.items()}
MENU_MAX = 60  # letters of a side menu line on this program's own screen


def menu_rules(cfg):
    """Return ([(key, label)], letters): the side menu lines this copy's screen shows.

    A copy made by Setup (frontend/city/home/template.js) reads the city's line under its place
    id, shows the picture's name under Home, and cuts a line at a small word's length.
    """
    setup = made_by_setup(cfg)
    boxes = [(place if setup else MENU_KEY.get(place, place), label)
             for place, label, _day, _night in slots() if not (setup and place == "home")]
    return boxes, choices.NODE_WORD_MAX if setup else MENU_MAX


def menu_words(cfg):
    """Return [{"id", "label", "word"}]: each place's saved side menu line ("" when none)."""
    words = cfg.get("page_words") if isinstance(cfg.get("page_words"), dict) else {}
    saved = words.get("menu_places") if isinstance(words.get("menu_places"), dict) else {}
    boxes, most = menu_rules(cfg)
    return [{"id": key, "label": label, "word": _one_line(saved.get(key))[:most]}
            for key, label in boxes]


def key_boxes():
    """Return every key box shown, empty, saying whether the key store already holds one."""
    out = []
    for name, words in k2_save.KEY_FIELDS:
        saved = k2_save.key_saved(name)
        out.append({"name": name, "words": words, "saved": saved,
                    "placeholder": KEY_SAVED if saved else KEY_NONE,
                    "note": KEY_KEEP if saved else KEY_SKIP})
    return out


def shown_settings(cfg):
    """Return the saved value of each shown settings box ({name: value}); never a key."""
    out = {}
    for name in k2_save.SHOWN_SETTINGS:
        if name in cfg and not k2_save.holds_key(name, cfg[name]):
            out[name] = cfg[name]
    return out


def made_by_setup(cfg):
    """Return util.setup_kind.is_template's answer for this config.

    Loaded when asked, not at the top: before an install Setup takes out only the few util files
    the page starts with, and setup_kind.py is not one of them.
    """
    import personal_path  # as in saved_config

    return personal_path.load_util("assistant_setup_kind", "setup_kind.py").is_template(cfg)


COMPANION = "drs-companion"  # companion_setup.NODE_ID (a test holds the two together)
NODE_TABLES = ("NODE_GROUP", "SETUP_ONLY_NODES")  # features.py: each node and its group


def program_nodes():
    """Return every node a copy made by Setup can have and its group ({id: group}), or None.

    Read from the program's features.py as text: importing it would bring in the whole program,
    the person's own tools too. None when the file or a table in it cannot be read.
    """
    import personal_path  # as in saved_config

    try:
        with open(os.path.join(personal_path.PROGRAM_ROOT, "features.py"), encoding="utf-8") as f:
            body = ast.parse(f.read()).body
        found = {part.targets[0].id: ast.literal_eval(part.value) for part in body
                 if isinstance(part, ast.Assign)
                 and getattr(part.targets[0], "id", "") in NODE_TABLES}
        return {node: group for table in NODE_TABLES for node, group in found[table].items()}
    except (OSError, SyntaxError, ValueError, KeyError, AttributeError):
        return None


def nodes_now_on(cfg):
    """Return every node on in a copy made by Setup with no single ticks saved, by its group.

    The rule of features.node_on (a test holds the two together), with the nodes this page does
    not show, such as Restart Claude. None when the program's own list cannot be read.
    """
    on = cfg.get("features")
    if cfg.get("nodes") is not True or not isinstance(on, dict):
        return []
    nodes = program_nodes()
    if nodes is None:
        return None
    return [current_node(node) for node, group in nodes.items() if on.get(group) is True]


# Home shows this section's items even with its switch off (template.js "always")
ALWAYS_ON_HOME = "system"


def companion_installed():
    """Say True when DRS Companion is installed on this computer."""
    import companion_setup  # beside personal_path, as in saved_config

    return companion_setup.installed() is not None


def nodes_to_start(cfg):
    """Return the nodes a first list starts from: every one on now and every one Home shows.

    System's show on Home with their switch off too. DRS Companion is left out unless it is
    installed: its program is downloaded once the list names it, as in
    first_run.section_for_usage_cards. None when the program's own list cannot be read.
    """
    now = nodes_now_on(cfg)
    if now is None:
        return None
    now += [current_node(node) for node, group in (program_nodes() or {}).items()
            if group == ALWAYS_ON_HOME and current_node(node) not in now]
    return [node for node in now if node != COMPANION or companion_installed()]


def nodes_shown(cfg):
    """Return the page's nodes that show ticked; [] for an install Setup did not make.

    With ticks saved ("nodes_on" is a list) those; without them a node goes by its group, with
    System's and DRS Companion as in nodes_to_start, and the GitHub node also needs an address.
    """
    if not made_by_setup(cfg):
        return []
    offered = [node for section in choices.SECTIONS for node in section["nodes"]]
    if isinstance(cfg.get("nodes_on"), list):
        ticked = [current_node(node) for node in cfg["nodes_on"]]
        return [node["id"] for node in offered if node["id"] in ticked]
    on = cfg.get("features")
    if cfg.get("nodes") is not True or not isinstance(on, dict):
        return []
    return [node["id"] for node in offered
            if (on.get(node["group"]) is True or node["group"] == ALWAYS_ON_HOME)
            and (node["id"] != COMPANION or companion_installed())
            and (not node["id"].endswith("-github") or cfg.get("github_url"))]


def tools_shown(cfg):
    """Return {everyday tool: whether it shows ticked}; {} for an install Setup did not make.

    The program's own rule (util/tool_ticks.py): only a saved false is off. WhatsApp goes by
    "whatsapp_enabled", the switch that starts it, so its tick and the box at Connect are one.
    """
    if not made_by_setup(cfg):
        return {}
    import personal_path  # as in saved_config

    tool_on = personal_path.load_util("assistant_tool_ticks", "tool_ticks.py").tool_on
    return {tool: cfg.get("whatsapp_enabled") is True if tool == "whatsapp"
            else tool_on(tool, cfg) for tool in TOOL_IDS}


def catalog(folder, khadijah_folder, clips_dir="", settings=True):
    """Return the page's private pieces for the catalog's "k2" entry (read only)."""
    cfg = saved_config(folder)
    boxes = key_boxes()
    return {
        "mode": "settings" if settings else "setup",
        "template": made_by_setup(cfg),  # a setup made for a person: its ticks show (R-PRV-98)
        "nodes_shown": nodes_shown(cfg),
        "tools_shown": tools_shown(cfg),
        "assistant_name": saved_name(folder),
        "places": places(folder, clips_dir, settings, cfg),
        "node_words": node_words(folder, cfg),
        "menu_words": menu_words(cfg),
        "menu_max": menu_rules(cfg)[1],
        "rows": rows(os.path.abspath(str(khadijah_folder)) if khadijah_folder else ""),
        "keys": boxes,
        "key_warning": key_warning(saved_name(folder)) if any(b["saved"] for b in boxes) else "",
        # yes or no only (screenshot fix 1): the secret address itself never reaches the page
        "calendar": {"address": k2_save.calendar_address_saved(),
                     "key_file": k2_save.key_saved(k2_save.KEY_FILE_NAME)},
        "shown": list(k2_save.SHOWN_SETTINGS),
        "settings": shown_settings(cfg),
        "ai_services": [dict(a) for a in k2_save.AI_SERVICES],
        "clips_note": "" if settings else clips_note(clips_dir),
    }
