"""The personal assistant template: what the home page is told at load, from what setup stored.

The home page (frontend/city/home) is built from a fixed list of sections and nodes. On the plain
install
(config.json "template": true) it reads one small script, /city/home/template-config.js, before anything else,
and reshapes itself from it: the sections that are switched on, a section named after the person's
city, the
person's own pictures and videos from the media folder, and a link to the sample video.
Without that key the script says null and the page stays exactly as it was built.

config.json keys read here (all optional; the rest come from features.py):
  "template": true             the switch (only a JSON true; setup writes it)
  "sports_in_city": true       the sports node sits in the city section instead of Personal Core
                               (only when sports are on and a city is typed)
  "nodes_on", "tools_on"       Setup's ticks (features.py, util/tool_ticks.py)
  "own_nodes", "own_sections"  the person's own links (own_links.py)
  "backdrops", "assistant_photo"  each place's loop and the photo (place_media.py)
  "github_url", "node_words"   the GitHub link and the small words under nodes, on every install
"""

import json
import math
import re

import features
import settings
from services import drone_model, node_ready, own_links, place_media
from util.plain_text import is_id, plain
from util.setup_kind import is_template
from util.tool_ticks import tool_on

VIDEO_URL = "https://youtu.be/412THofH7Jc"  # the sample video, shown on Home as a link
# the everyday tools with a menu line (Setup's BACKDROP_TOOLS)
MENU_TOOLS = ("calendar", "tasks", "whatsapp")


def _disabled(cfg):
    """Every node that is off for this config, and the GitHub node when no address is saved."""
    off = features.disabled_node_ids(cfg)
    if features.GITHUB_NODE not in off and not _github_page(cfg):
        off.append(features.GITHUB_NODE)
    return off


def view(cfg=None, media_dir=None):
    """The setup the page reads, or None when this install is not the template."""
    cfg = features.saved_config() if cfg is None else cfg
    if not is_template(cfg):
        return None
    city = features.location(cfg)["city"]
    folder = settings.HOME_MEDIA_DIR if media_dir is None else media_dir
    ticked = features.ticked_nodes(cfg)
    groups = {group: features.enabled(group, cfg) for group in features.GROUPS}
    return {
        "assistant": settings.assistant_name_from(cfg),
        "city": city,
        "features": groups,
        "disabled": _disabled(cfg),
        "lacking": node_ready.lacking(cfg),  # off, System items too
        "sports_in_city": cfg.get("sports_in_city") is True and groups["sports"] and bool(city),
        "sports_label": features.sports_label(cfg),
        # None: the groups decide
        "nodes_on": None if ticked is None else sorted(ticked & set(features.all_node_ids(cfg))),
        "tools_on": {tool: tool_on(tool, cfg) for tool in MENU_TOOLS},
        "own_nodes": own_links.nodes(cfg),
        "own_sections": own_links.sections(cfg),
        "media": place_media.loops(folder),
        "backdrops": place_media.backdrops(cfg, folder),  # each place's own loop, "" for plain
        "backdrop_titles": place_media.titles(cfg, folder),  # the loop's own name, never the city
        "face_photo": place_media.face_photo(cfg, folder),  # "" keeps the globe
        "video_url": VIDEO_URL,
        "hour24": _hour24(cfg),  # the clock chosen at setup (time_style)
    }


def sun_place(cfg):
    """The saved latitude and longitude as {"lat", "lon"}, or None unless both are real numbers in range.

    The home page's sun maths reads it (window.CITY_SUN), so day and night follow the saved place.
    """
    place = features.location(cfg)
    lat, lon = place["latitude"], place["longitude"]
    for value, limit in ((lat, 90), (lon, 180)):
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return None
        if not math.isfinite(value) or abs(value) > limit:
            return None
    return {"lat": lat, "lon": lon}


def _hour24(cfg):
    """True for the 24-hour clock, by the rule the spoken clock uses (util/clock_style.py
    is_hour24), so the page and the voice agree. Without that rule (her own clock_style.py, only
    outside the package) the 24-hour clock is kept."""
    from util import clock_style

    rule = getattr(clock_style, "is_hour24", None)
    return True if rule is None else bool(rule(cfg))


def script(cfg=None, media_dir=None):
    """The script text: window.CITY_TEMPLATE = {...}; or null.

    A second line, window.NODE_WORDS = {...};, follows only when config.json holds a small
    word for a node (setup 1.2.0, R-INS-90), on a plain copy and on the template alike.
    """
    cfg = features.saved_config() if cfg is None else cfg
    data = view(cfg, media_dir)
    text = (
        "window.CITY_TEMPLATE = "
        + (json.dumps(data, ensure_ascii=True).replace("</", "<\\/") if data else "null")
        + ";\n"
    )
    # every install: the clock chosen at setup, the assistant's name (the page reads CITY_TEMPLATE
    # first, then this) and the drone a new flight is for
    setup = {"assistant": settings.assistant_name_from(cfg), "hour24": _hour24(cfg),
             "drone": drone_model.default_name(cfg)}
    github = _github_page(cfg)
    if github:
        setup["github_url"] = github  # the page's GitHub link opens it (config.json "github_url")
    text += ("window.CITY_SETUP = "
             + json.dumps(setup, ensure_ascii=True).replace("</", "<\\/") + ";\n")
    sun = sun_place(cfg)
    if sun:
        text += "window.CITY_SUN = " + json.dumps(sun) + ";\n"
    words = node_words(cfg)
    if words:
        text += (
            "window.NODE_WORDS = "
            + json.dumps(words, ensure_ascii=True).replace("</", "<\\/")
            + ";\n"
        )
    return text


NODE_WORD_MAX = 30  # letters of the small word under a node (as choices_catalog.py)
# the person's own GitHub page: https://github.com/<name> or .../<name>/<repo>, nothing else
GITHUB_PAGE = re.compile(
    r"^https://github\.com/[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})(?:/[A-Za-z0-9._-]{1,100})?$")


def _github_page(cfg):
    """Return config.json's "github_url" when it is a GitHub page (GITHUB_PAGE), else ""."""
    url = cfg.get("github_url") if isinstance(cfg, dict) else None
    good = isinstance(url, str) and GITHUB_PAGE.fullmatch(url) and not re.search(r"/\.\.?$", url)
    return url if good else ""


def node_words(cfg):
    """config.json "node_words" {node id: word}, each word cleaned again; {} when none."""
    raw = cfg.get("node_words") if isinstance(cfg, dict) else None
    if not isinstance(raw, dict):
        return {}
    out = {}
    for key, value in raw.items():
        if not (is_id(key) and isinstance(value, str)):
            continue
        word = plain(value.replace("&", ""), NODE_WORD_MAX)
        if word:
            out[key] = word
    return out
