"""Which optional parts are switched on, where the person lives and what the assistant is called.

Everything here comes from config.json (first_run.py writes it), and every key is optional. A key that is missing, an
empty text, an empty list or null counts as not set, and not set means left out: no nodes, no city, no currency, no
teams, no cinema. Nothing here falls back to anyone's own place, teams or names.

config.json keys read here:
  "assistant_name": "..."                 the assistant's name (settings.assistant_name_from: "Assistant" when unset)
  "nodes": true | false                   false (or unset): the page draws no nodes, every group below counts as off,
                                          and the server does no work for any of them
  "features": {"money": true, ...}        with nodes on, a group is on only when it is true here; a group that is off
                                          has no nodes and the server does no work for it
  "nodes_on": ["<node id>", ...]          Setup's single-node ticks: only these nodes are on (an
                                          empty list: none), whatever their groups say; unset or
                                          not a list: the groups decide
  "template": true                        this copy was made by Setup (util/setup_kind.py)
  "location": {"city", "region", "country", "country_code", "latitude", "longitude", "timezone", "currency",
               "water_utility"}           the person's place; an unset key is left out (no coordinates: no weather line,
                                          no currency: no exchange-rate line, no time zone: the computer's own)
  "timezone": "Area/City"                 the older top-level key; when present it wins over location.timezone
  "user_units": "imperial" | "metric"     the units every reply, the weather line and the screen description use; unset:
                                          imperial in the US, Liberia and Myanmar (location.country_code), else metric
  "screens": [{"label", "inches", "width_px", "height_px", "scale"}, ...]
                                          the person's screens, for the page's continuous size scale (all keys optional)
  "readout_title": "..."                  the heading over the machine readout; unset: READOUT_TITLE_DEFAULT
  "group_labels": {"<id or name>": "..."} the menu words for the groups; unset: graph-nodes.js's own (group_labels())
  "narrate_default": "on" | "off"         what the Narrate switch starts as; unset: off (narrate_default())
  "face_rest_seconds": 0, "face_style": "glow" | "cutout"
                                          the face look's still frame and its base; unset: 0 and glow (face_options())
  "cinema": {"mode", "theater_name", "theater_url", "city", ...}
                                          only its display name (whole city, or one chosen theater) is sent to the page
                                          (services/cinema.py reads the rest; "provider", "format_word" and "genres" are
                                          read only by a cinema add-on)

Nothing here raises: a config.json that cannot be read counts as one with none of these keys, and a key of the wrong
type is ignored with one warning in the server log.
"""

import logging
import math
import os
import re
from datetime import datetime
from zoneinfo import ZoneInfo

from util import config_loader
import settings
from util.logutil import warn_once
from util.setup_kind import is_template

log = logging.getLogger("assistant.features")

GROUPS = ("money", "market_research", "system", "sports", "claude", "google", "local_digest", "cinema", "video")

# Node id (frontend/city/home/parts/graph-nodes.js) -> the group that switches it.
NODE_GROUP = {
    "claude-usage": "claude",
    "restart-claude": "claude",
    "gemini-usage": "claude",  # the AI section (its id stays "claude")
    "server-info": "system",
    "storage-auditor": "system",
    "flush-resources": "system",
    "network-doctor": "system",
    "khadijah-github": "system",
    "great-debate": "market_research",
    "local-llm": "market_research",
    "reverse-engineer": "market_research",
    "google-news": "google",
    "ibkr-tracker": "money",
    "webull-main": "money",
    "webull-crypto": "money",
    "portfolio-status": "money",
    "drs-companion": "video",
    "mission-planner": "video",
    "local-news": "local_digest",
    "sports-teams": "sports",
    "in-theaters": "cinema",
    "coming-soon": "cinema",
}

# Nodes only a copy made by Setup can have, and the group that decides when it saved no ticks.
# Kept out of NODE_GROUP, whose nodes belong to every install.
SETUP_ONLY_NODES = {
    "premiere-pro": "video",  # for now it only opens the program (routes/premiere.py)
}

GITHUB_NODE = "khadijah-github"  # the GitHub link's node; Setup saves it as "your-github"

# What location() starts from: an unset place. Every key a person did not give stays empty.
UNSET_PLACE = {
    "city": "",
    "region": "",
    "country": "",
    "country_code": "",
    "latitude": None,  # no coordinates: there is no weather line
    "longitude": None,
    "timezone": "",  # no time zone: timezone_info() uses the computer's own
    "currency": "",  # no currency, or USD: there is no exchange-rate line
    "water_utility": "",  # named in the local alert search and the emergency rule only when given
}

_TEXT_KEYS = ("city", "region", "country", "country_code", "timezone", "currency", "water_utility")


def _cfg():
    try:
        return config_loader.load_config()
    except RuntimeError as e:  # no config.json or a broken one: every answer is the unset one
        warn_once(log, "reading config.json for features", e)
        return {}


def saved_config():
    """config.json as saved, read now ({} when it is missing or broken): the one public reader
    for the other modules (services/city_template.py, services/ai_usage.py)."""
    return _cfg()


_warned = set()


def warn_config(key, problem):
    """One warning per bad config.json key for the life of the process: the page asks every few seconds, and the log
    should say it once. Used by every reader of these keys (services/sports.py and services/cinema.py too)."""
    if key not in _warned:
        _warned.add(key)
        log.warning("config.json: %s %s (ignored)", key, problem)


def _flag(value, key):
    """True only for a JSON true; null counts as not set (false), anything else that is not true or false is reported."""
    if value is not None and not isinstance(value, bool):
        warn_config(key, "is not true or false, so it counts as false")
    return value is True


def nodes_on(cfg=None):
    """config.json's "nodes": true. False when it is false or unset: the page then draws no nodes and no group is on."""
    cfg = _cfg() if cfg is None else cfg
    return _flag(cfg.get("nodes"), '"nodes"')


def enabled(group, cfg=None):
    """True when nodes are on and config.json's "features" block sets this group to true."""
    cfg = _cfg() if cfg is None else cfg
    if not nodes_on(cfg):
        return False
    block = cfg.get("features")
    if not isinstance(block, dict):
        if block is not None:
            warn_config('"features"', "is not a {...} block")
        return False
    return _flag(block.get(group), f'"features" "{group}"')


def current_node_id(node_id):
    """A saved node id as this file names it: any "<word>-github" is the GitHub node."""
    return GITHUB_NODE if node_id.endswith("-github") else node_id


def ticked_nodes(cfg=None):
    """config.json's "nodes_on" as a set of node ids, or None when it is unset or not a list (the
    groups then decide). An empty list is an empty set: nothing is ticked."""
    cfg = _cfg() if cfg is None else cfg
    raw = cfg.get("nodes_on")
    if raw is None:
        return None
    if not isinstance(raw, list):
        warn_config('"nodes_on"', "is not a list")
        return None
    return {current_node_id(node_id) for node_id in raw if isinstance(node_id, str)}


def node_on(node_id, cfg):
    """node_enabled() for the given config. With ticks saved, only a ticked node is on. Without
    them a node goes by its group, and one of SETUP_ONLY_NODES needs a copy made by Setup too."""
    node_id = str(node_id or "")
    group = NODE_GROUP.get(node_id) or SETUP_ONLY_NODES.get(node_id)
    if group is None:
        return nodes_on(cfg)
    ticked = ticked_nodes(cfg)
    if ticked is not None:
        return nodes_on(cfg) and node_id in ticked
    if node_id in SETUP_ONLY_NODES and not is_template(cfg):
        return False
    return enabled(group, cfg)


def node_enabled(node_id):
    """True for a node that is on (node_on()); a core node (no group) is on whenever nodes are.
    A card from your own tools folder has no group here; its own needs are checked where its
    cards are read (util/tool_cards.py)."""
    return node_on(node_id, _cfg())


def all_node_ids(cfg=None):
    """Every node this install can have: SETUP_ONLY_NODES only on a copy made by Setup."""
    cfg = _cfg() if cfg is None else cfg
    return [*NODE_GROUP, *(SETUP_ONLY_NODES if is_template(cfg) else ())]


def enabled_node_ids():
    return [node_id for node_id in all_node_ids() if node_enabled(node_id)]


def disabled_node_ids(cfg=None):
    """Every node that is off: with nodes off, all of them; otherwise the nodes that are not
    ticked, or, with no ticks saved, those of the groups that are off."""
    cfg = _cfg() if cfg is None else cfg
    return [node_id for node_id in all_node_ids(cfg) if not node_on(node_id, cfg)]


def debug_chrome_needed():
    """The debug Chrome is only ever used by the Claude Usage scrape (claude), the IBKR report (money), the two cinema
    reads (cinema) and, when config.json names pages for them, the local digest's extra pages ("local_sources",
    "activities_source"). With all of those off nothing starts it, so nothing should watch or report it."""
    if enabled("claude") or enabled("money") or enabled("cinema"):
        return True
    extras = local_extras_config()
    return enabled("local_digest") and bool(extras["sources"] or extras["activities"])


LOCAL_EXTRAS_LIMIT_MAX = 10  # headlines kept per extra source, at most
LOCAL_EXTRAS_LIMIT_DEFAULT = 8
LOCAL_EXTRAS_NAME_MAX = 40


def _web_address(value):
    """value when it is an http(s) address, else ""."""
    value = value.strip() if isinstance(value, str) else ""
    return value if re.match(r"^https?://[^\s/]+", value) else ""


def _extras_limit(entry, where):
    raw = entry.get("limit")
    if raw is None:
        return LOCAL_EXTRAS_LIMIT_DEFAULT
    value = _plain_number(raw)
    if value is not None and value == int(value) and 1 <= value <= LOCAL_EXTRAS_LIMIT_MAX:
        return int(value)
    warn_config(f"{where} limit", f"is not a whole number from 1 to {LOCAL_EXTRAS_LIMIT_MAX}")
    return LOCAL_EXTRAS_LIMIT_DEFAULT


def _extras_name(entry, where):
    name = entry.get("name")
    if isinstance(name, str) and name.strip():
        return " ".join(name.split())[:LOCAL_EXTRAS_NAME_MAX]
    warn_config(f"{where} name", "is missing")
    return ""


def local_extras_config(cfg=None):
    """The local digest's optional extra sources, cleaned (an entry with a missing or bad name, address or pattern is left
    out with one warning):
      "local_rss": [{"name", "url", "limit", "on_card"}]      a site's own RSS feed: its headlines join the alert search,
                                                              and, unless "on_card" is false, show as their own section on
                                                              the local-news card with their links
      "local_sources": [{"name", "url", "href_regex", "limit"}]
                                                              a news page read in the debug Chrome: every link whose address
                                                              matches href_regex (a regular expression) with a headline's
                                                              length of text, shown as its own section on the card
      "activities_source": {"title", "url", "keywords", "limit"}
                                                              a listings page read in the debug Chrome about once a week: the
                                                              texts holding one of the keywords, shown under "title"
    Returns {"rss": [...], "sources": [...], "activities": {...} or None}; all empty when unset (the card and the brief
    are then exactly as without them)."""
    cfg = _cfg() if cfg is None else cfg
    out = {"rss": [], "sources": [], "activities": None}
    for key, kind in (("local_rss", "rss"), ("local_sources", "sources")):
        raw = cfg.get(key)
        if raw is None:
            continue
        if not isinstance(raw, list):
            warn_config(f'"{key}"', "is not a list")
            continue
        for i, entry in enumerate(raw, 1):
            where = f'"{key}" entry {i}'
            if not isinstance(entry, dict):
                warn_config(where, "is not a {...} block")
                continue
            name, url = _extras_name(entry, where), _web_address(entry.get("url"))
            if not url:
                warn_config(f"{where} url", "is not an http(s) address")
            if not (name and url):
                continue
            item = {"name": name, "url": url, "limit": _extras_limit(entry, where)}
            if kind == "rss":
                item["on_card"] = entry.get("on_card") is not False
            else:
                pattern = entry.get("href_regex")
                try:
                    re.compile(pattern if isinstance(pattern, str) and pattern.strip() else "(")
                except re.error:
                    warn_config(f"{where} href_regex", "is not a regular expression")
                    continue
                item["href_regex"] = pattern.strip()
            out[kind].append(item)
    raw = cfg.get("activities_source")
    if raw is not None and not isinstance(raw, dict):
        warn_config('"activities_source"', "is not a {...} block")
    elif isinstance(raw, dict):
        url = _web_address(raw.get("url"))
        keywords = raw.get("keywords")
        keywords = [k.strip().lower() for k in keywords if isinstance(k, str) and k.strip()] if isinstance(keywords, list) else []
        title = raw.get("title")
        title = " ".join(title.split())[:LOCAL_EXTRAS_NAME_MAX] if isinstance(title, str) and title.strip() else "Activities"
        if url and keywords:
            out["activities"] = {"title": title, "url": url, "keywords": keywords, "limit": _extras_limit(raw, '"activities_source"')}
        elif raw.get("url") or raw.get("keywords"):  # an empty block (the template's) is simply not set
            warn_config('"activities_source"', "needs an http(s) url and a list of keywords")
    return out


def _valid_zone(name):
    try:
        ZoneInfo(name)
        return True
    except (KeyError, ValueError, OSError) as e:  # an unknown zone name, or a name that is not a path
        warn_once(log, "time zone in config.json", e)
        return False


def _number(value):
    """The value as a finite number, or None. 1e999, NaN and the texts "inf" and "nan" are no
    number: JSON has no word for them, so the page could not be sent them."""
    if isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):  # OverflowError: a whole number too large for a float
        return None
    return number if math.isfinite(number) else None


def location(cfg=None):
    """The person's place as a new dict with every key of UNSET_PLACE; a key config.json does not give stays empty. The
    time zone is the top-level "timezone" when present, else location.timezone; a name that is not a real zone counts
    as not set (timezone_info() then uses the computer's own)."""
    cfg = _cfg() if cfg is None else cfg
    block = cfg.get("location")
    if block is not None and not isinstance(block, dict):
        warn_config('"location"', "is not a {...} block")
    block = block if isinstance(block, dict) else {}
    out = dict(UNSET_PLACE)
    for key in _TEXT_KEYS:
        value = block.get(key)
        if isinstance(value, str) and value.strip():
            out[key] = value.strip()
        elif value is not None and not isinstance(value, str):
            warn_config(f'"location" "{key}"', "is not text")
    for key in ("latitude", "longitude"):
        value = block.get(key)
        if value is None or (isinstance(value, str) and not value.strip()):
            continue
        out[key] = _number(value)
        if out[key] is None:
            warn_config(f'"location" "{key}"', "is not a number, so there is no weather line")
    if out["latitude"] is None or out["longitude"] is None:  # half a position is no position
        out["latitude"] = out["longitude"] = None
    top_zone = cfg.get("timezone")
    if isinstance(top_zone, str) and top_zone.strip():
        out["timezone"] = top_zone.strip()
    elif top_zone is not None and not isinstance(top_zone, str):
        warn_config('"timezone"', "is not text")
    if out["timezone"] and not _valid_zone(out["timezone"]):
        out["timezone"] = ""
    out["country_code"] = out["country_code"].upper()
    out["currency"] = out["currency"].upper()
    return out


def timezone_info(cfg=None):
    """The person's time zone as a tzinfo: location()'s zone, or the computer's own when config.json names none."""
    name = location(cfg)["timezone"]
    if name:
        try:
            return ZoneInfo(name)
        except (KeyError, ValueError, OSError) as e:  # only if the zone data itself is missing on this computer
            warn_once(log, "time zone data", e)
    return datetime.now().astimezone().tzinfo


def assistant_name():
    """config.json's "assistant_name", or "Assistant" (settings.assistant_name_from)."""
    return settings.assistant_name_from(_cfg())


def sports_label(cfg=None):
    """The sports node's label and card title: the answer to "What should the sports card be called?" (config "sports_home")
    as it is when it already says "sport", else "<answer> Sports Teams"; "Sports Teams" when unset."""
    cfg = _cfg() if cfg is None else cfg
    value = cfg.get("sports_home")
    value = value.strip() if isinstance(value, str) else ""
    if not value:
        return "Sports Teams"
    return value if "sport" in value.lower() else f"{value} Sports Teams"


def labels():
    """The names the page shows for the nodes and texts that carry the assistant's name or the person's place."""
    name = assistant_name()
    city = location()["city"]
    return {
        "assistant": name,
        "server_info": f"{name} Server Info",
        "server_card": f"{name} Server",
        "activation": f"Hey {name}",
        "digest": f"{city} News" if city else "Local News",
        "sports": sports_label(),
        "in_theaters": "In Theaters",
        "coming_soon": "Coming Soon",
    }


UNIT_SYSTEMS = ("imperial", "metric")
IMPERIAL_COUNTRIES = ("US", "LR", "MM")  # the countries that still measure in miles, pounds and degrees Fahrenheit


def units(cfg=None):
    """ "imperial" or "metric": config.json's "user_units"; when unset, imperial for a country in IMPERIAL_COUNTRIES
    (location.country_code) and metric for every other country or no country."""
    cfg = _cfg() if cfg is None else cfg
    value = cfg.get("user_units")
    if isinstance(value, str) and value.strip().lower() in UNIT_SYSTEMS:
        return value.strip().lower()
    if value is not None and not (isinstance(value, str) and not value.strip()):
        warn_config('"user_units"', 'is not "imperial" or "metric"')
    return "imperial" if location(cfg)["country_code"] in IMPERIAL_COUNTRIES else "metric"


def user_agent():
    """What an outgoing request names itself (the calendar feeds): "<assistant name>/1.0", with every character a header
    cannot carry left out."""
    word = re.sub(r"[^A-Za-z0-9._-]", "", assistant_name()) or settings.DEFAULT_ASSISTANT_NAME
    return f"{word}/1.0"


SCREEN_INCHES_RANGE = (5.0, 200.0)
SCREEN_PX_RANGE = (320, 20000)
SCREEN_SCALE_RANGE = (0.7, 1.5)  # the manual nudge in a "screens" entry


def _plain_number(value):
    """A finite JSON number (not a bool, not a string), or None."""
    return _number(value) if isinstance(value, (int, float)) else None


def _screen_entry(i, entry):
    """One cleaned "screens" entry; a key that is the wrong type or out of range is left out with one warning."""
    where = f'"screens" entry {i}'
    out = {}
    label = entry.get("label")
    if isinstance(label, str) and label.strip():
        out["label"] = label.strip()[:40]
    elif label is not None:
        warn_config(f"{where} label", "is not text")
    if "inches" in entry:
        inches = _plain_number(entry["inches"])
        if inches is not None and SCREEN_INCHES_RANGE[0] <= inches <= SCREEN_INCHES_RANGE[1]:
            out["inches"] = inches
        else:
            warn_config(f"{where} inches", f"is not a number from {SCREEN_INCHES_RANGE[0]:g} to {SCREEN_INCHES_RANGE[1]:g}")
    if "width_px" in entry or "height_px" in entry:
        size = [_plain_number(entry.get(k)) for k in ("width_px", "height_px")]
        if all(v is not None and v == int(v) and SCREEN_PX_RANGE[0] <= v <= SCREEN_PX_RANGE[1] for v in size):
            out["width_px"], out["height_px"] = int(size[0]), int(size[1])
        else:
            warn_config(f"{where} width_px/height_px", f"are not both whole numbers from {SCREEN_PX_RANGE[0]} to {SCREEN_PX_RANGE[1]}")
    if "scale" in entry:
        scale = _plain_number(entry["scale"])
        if scale is not None and SCREEN_SCALE_RANGE[0] <= scale <= SCREEN_SCALE_RANGE[1]:
            out["scale"] = scale
        else:
            warn_config(f"{where} scale", f"is not a number from {SCREEN_SCALE_RANGE[0]} to {SCREEN_SCALE_RANGE[1]}")
    return out


def screens(cfg=None):
    """config.json's "screens", cleaned: a list of dicts holding only the keys that are valid (label, inches, width_px and
    height_px together, scale). An entry that is not a {...} block, or has nothing valid left, is dropped. [] when unset."""
    cfg = _cfg() if cfg is None else cfg
    raw = cfg.get("screens")
    if raw is None:
        return []
    if not isinstance(raw, list):
        warn_config('"screens"', "is not a list")
        return []
    out = []
    for i, entry in enumerate(raw, 1):
        if not isinstance(entry, dict):
            warn_config(f'"screens" entry {i}', "is not a {...} block")
            continue
        cleaned = _screen_entry(i, entry)
        if cleaned:
            out.append(cleaned)
    return out


def cinema_block(cfg=None):
    """config.json's "cinema" block as a dict ({} when there is none or it is not a {...} block)."""
    cfg = _cfg() if cfg is None else cfg
    raw = cfg.get("cinema")
    if raw is not None and not isinstance(raw, dict):
        warn_config('"cinema"', "is not a {...} block")
    return raw if isinstance(raw, dict) else {}


def cinema_theater(cfg=None):
    """The cinema the In Theaters card names, or "" when no cinema is set up: the chosen theater's name (cinema.mode ==
    "single_theater") or the city, marked as every theater there (cinema.mode == "city"). services/cinema.py names the
    cinema the same way, so the page's first title and the cinema read always agree."""
    block = cinema_block(cfg)
    mode =str(block.get("mode") or "").strip().lower()
    if mode == "single_theater":
        name = block.get("theater_name")
        return name.strip() if isinstance(name, str) and name.strip() else ""
    if mode == "city":
        city = block.get("city")
        city = city.strip() if isinstance(city, str) else ""
        city = city or location(cfg).get("city", "")
        return f"{city} (all theaters)" if city else ""
    return ""


READOUT_TITLE_DEFAULT = "SYSTEM STATUS"  # the same words as first_run.py and frontend/features.js
READOUT_TITLE_MAX = 40


def readout_title(cfg=None):
    """config.json's "readout_title", trimmed and cut to READOUT_TITLE_MAX letters, or READOUT_TITLE_DEFAULT."""
    cfg = _cfg() if cfg is None else cfg
    value = cfg.get("readout_title")
    if value is not None and not isinstance(value, str):
        warn_config("readout_title", "is not text")
        value = ""
    title = " ".join((value or "").split())[:READOUT_TITLE_MAX]
    return title or READOUT_TITLE_DEFAULT


GROUP_LABEL_MAX = 40  # letters kept of one "group_labels" text


def group_labels(cfg=None):
    """config.json's "group_labels": {"<section id, group name or menu word>": "<text>"}, the words the menu and the
    group's page show instead of the menu words in graph-nodes.js (GROUP_SECTIONS). Keys are compared without case
    (shell-core.js matches them against a section's id, its group's name and its menu word). {} when unset: every group
    keeps its own menu word."""
    cfg = _cfg() if cfg is None else cfg
    raw = cfg.get("group_labels")
    if raw is None:
        return {}
    if not isinstance(raw, dict):
        warn_config('"group_labels"', "is not a {...} block")
        return {}
    out = {}
    for key, value in raw.items():
        text = " ".join(value.split())[:GROUP_LABEL_MAX] if isinstance(value, str) else ""
        name = " ".join(str(key).split()).lower()
        if not text or not name:
            warn_config(f'"group_labels" "{key}"', "is not a text with a name")
            continue
        out[name] = text
    return out


NARRATE_DEFAULTS = ("on", "off")


def narrate_default(cfg=None):
    """config.json's "narrate_default": "on" or "off", what the panel's Narrate switch starts as until the person flips it
    (that choice is kept in the browser and wins). "off" when unset."""
    cfg = _cfg() if cfg is None else cfg
    value = cfg.get("narrate_default")
    if isinstance(value, str) and value.strip().lower() in NARRATE_DEFAULTS:
        return value.strip().lower()
    if value is not None:
        warn_config('"narrate_default"', 'is not "on" or "off"')
    return "off"


FACE_STYLES = ("glow", "cutout")  # glow: a glowing base in the mood color under the face; cutout: nothing drawn under it
FACE_REST_RANGE = (0.0, 600.0)  # seconds into the face video
FACE_VIDEO_NAME = "assistant_face.webm"  # in frontend/faces/ (frontend/assistant-face.js KF_VIDEO)


def face_options(cfg=None):
    """The face look's settings for the page: "rest_seconds" (config.json "face_rest_seconds", the second of the clip held
    while the assistant is not talking; 0 when unset), "style" (config.json "face_style", "glow" or "cutout"; "glow" when
    unset) and "version" (the face video's modified time, so the page asks for a replaced video anew; "" when there is
    no video)."""
    cfg = _cfg() if cfg is None else cfg
    rest = 0.0
    raw = cfg.get("face_rest_seconds")
    if raw is not None:
        value = _plain_number(raw)
        if value is not None and FACE_REST_RANGE[0] <= value <= FACE_REST_RANGE[1]:
            rest = value
        else:
            warn_config('"face_rest_seconds"', f"is not a number from {FACE_REST_RANGE[0]:g} to {FACE_REST_RANGE[1]:g}")
    style = cfg.get("face_style")
    if isinstance(style, str) and style.strip().lower() in FACE_STYLES:
        style = style.strip().lower()
    else:
        if style is not None:
            warn_config('"face_style"', 'is not "glow" or "cutout"')
        style = "glow"
    try:
        version = str(int(os.path.getmtime(os.path.join(settings.FRONTEND_DIR, "faces", FACE_VIDEO_NAME))))
    except OSError:  # no face video: the page wears the sphere
        version = ""
    return {"rest_seconds": rest, "style": style, "version": version}


def public_view():
    """What GET /api/features sends the page. No key, path or other secret is ever in it. "cinema" is there only when a
    cinema is set up; "location.timezone" is "" when config.json names none (the page then uses the computer's own)."""
    loc = location()
    view = {
        "assistant_name": assistant_name(),
        "labels": labels(),
        "location": {k: loc[k] for k in ("city", "country", "country_code", "currency", "timezone", "latitude", "longitude")},
        "units": units(),
        "screens": screens(),
        "readout_title": readout_title(),
        "nodes": nodes_on(),
        "features": {group: enabled(group) for group in GROUPS},
        "disabled": disabled_node_ids(),
        "group_labels": group_labels(),
        "narrate_default": narrate_default(),
        "face": face_options(),
    }
    theater = cinema_theater()
    if theater:
        view["cinema"] = {"theater": theater}
    view["cinema_site"] = {  # the cinema cards' link prefixes and words; "" each when "cinema_site" is not filled
        "order_url_prefix": settings.CINEMA_ORDER_URL_PREFIX,
        "coming_soon_page_prefix": settings.COMING_SOON_PAGE_PREFIX,
        "chain_name": settings.CINEMA_CHAIN_NAME,
        "format_label": settings.CINEMA_FORMAT_LABEL,
    }
    view["map_center"] = map_center()
    return view


def map_center(cfg=None):
    """config.json "map_center" {"lat", "lon"}: where the drone maps open before a mission has a point; None when it
    is not two numbers in range (the maps then open on the whole world)."""
    cfg = _cfg() if cfg is None else cfg
    raw = cfg.get("map_center")
    if not isinstance(raw, dict):
        return None
    lat, lon = _number(raw.get("lat")), _number(raw.get("lon"))
    if lat is None or lon is None or not (-90 <= lat <= 90 and -180 <= lon <= 180):
        return None
    return {"lat": lat, "lon": lon}
