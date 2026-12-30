"""The City page, her official home screen (15-NOV-26). Her address / sends the browser here (routes/pages.py); her
old page is removed (2026-11-19).

    /city, /city/, /city/home   -> redirect to /city/home/ (the slash matters: the page links its clips as ../assets/)
    /city/home/<file>           -> CITY_HOME_DIR, frontend/city/home (index.html, app.js, boot.js, city.css, tracks-*.js);
                                   the shared scripts (three.min.js, graph-nodes.js, cards.js ...)
                                   and vendor/ are in parts/, the node logos in logos/. The page
                                   gets her content policy from routes/security.py.
    /city/home/template-config.js -> not a file: the personal assistant template's setup as one script line (services/
                                   city_template.py), "window.CITY_TEMPLATE = null;" unless config.json says "template": true
    /city/home/tools/<name>     -> CITY_TOOLS_DIR, scripts/city: only the few measurement results the page's own checks
                                   read (TOOLS_DATA), never the scripts themselves
    /city/assets/<file>         -> CITY_ASSETS_DIR, the 4K clips (their own setting; they stay where they were made);
                                   video and picture files only (ASSET_TYPES), never the notes kept beside them;
                                   byte ranges come from Starlette's FileResponse, so videos seek and loop
    /city/bridge/bridge-*.js    -> frontend/city, the bridge scripts only (never the notes or the backup folder)

The page folder is CITY_HOME_DIR; the clips folder is the one setting CITY_ASSETS_DIR. The folders are looked up on
each request, so a missing City folder gives a 404 there and never stops her server from starting."""

import os
import re

from fastapi import APIRouter
from fastapi.responses import FileResponse, RedirectResponse, Response

from routes.pages import head_icon
from services import city_template, place_media
from settings import FRONTEND_DIR, HOME_MEDIA_DIR, PROJECT_ROOT
import features
from util import home_media, personal, tool_cards


CITY_HOME_DIR = os.path.join(FRONTEND_DIR, "city", "home")  # The City's page is part of her app (2026-11-15)
CITY_ASSETS_DIR = HOME_MEDIA_DIR  # the clips folder comes from the one setting (settings.HOME_MEDIA_DIR)
CITY_BRIDGE_DIR = os.path.join(FRONTEND_DIR, "city")
CITY_TOOLS_DIR = os.path.join(PROJECT_ROOT, "scripts", "city")  # the tools that measure the clips
TOOLS_DATA = frozenset(  # the results files the page's checks read (T53, T61 to T64, T67, T70 to T72)
    {"clips4k.json", "results-loopcheck.json", "results-srcwidths.json", "results-litspots.json", "results-ghost.json"}
)
ASSET_TYPES = frozenset({".mp4", ".webm", ".jpg", ".jpeg", ".png", ".webp"})  # what the clips folder may hand out

HOME_PATH = "/city/home/"
LOGO_PREFIX = "logos/"  # the node logos: the one media folder is looked in first
PICTURE_TYPES = frozenset({".jpg", ".jpeg", ".png", ".webp", ".svg", ".gif"})
_BRIDGE_NAME = re.compile(r"bridge-[a-z0-9-]+\.js")
_NO_CACHE = {"Cache-Control": "no-cache"}  # re-checked on every load, a cheap 304 when nothing changed
_TYPES = {  # fixed, so a Windows registry entry cannot change what the browser is told
    ".html": "text/html; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".json": "application/json",
    ".mp4": "video/mp4",
    ".webm": "video/webm",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
    ".svg": "image/svg+xml",
    ".css": "text/css; charset=utf-8",
    ".ico": "image/x-icon",
    ".gif": "image/gif",
    ".aff": "text/plain; charset=utf-8",  # the spelling dictionary (parts/vendor/spell)
    ".dic": "text/plain; charset=utf-8",
    ".txt": "text/plain; charset=utf-8",  # the vendor licence notes
}

router = APIRouter()


def _file_in(base, relative):
    """The full path of `relative` inside `base`, or None when it is missing, a folder, or outside `base`."""
    try:
        if not os.path.isdir(base):
            return None
        root = os.path.normcase(os.path.realpath(base))
        target = os.path.normcase(os.path.realpath(os.path.join(root, relative)))
        if os.path.commonpath([root, target]) != root or not os.path.isfile(target):
            return None
        return target
    except (ValueError, OSError):  # another drive, a bad character
        return None


def _own_logo(path):
    """The media folder's own file for this logos/ address, or None (separation plan step 9)."""
    if not path.startswith(LOGO_PREFIX) or os.path.splitext(path)[1].lower() not in PICTURE_TYPES:
        return None
    return _file_in(CITY_ASSETS_DIR, path[len(LOGO_PREFIX):])


def _send(path, extra=None):
    if path is None:
        return Response("Not found", status_code=404)
    headers = dict(_NO_CACHE, **(extra or {}))
    return FileResponse(path, media_type=_TYPES.get(os.path.splitext(path)[1].lower()), headers=headers)


@router.api_route("/city", methods=["GET", "HEAD"], include_in_schema=False)
@router.api_route("/city/", methods=["GET", "HEAD"], include_in_schema=False)
@router.api_route("/city/home", methods=["GET", "HEAD"], include_in_schema=False)
async def city_to_home():
    return RedirectResponse(HOME_PATH, status_code=307)


@router.api_route("/city/home/tools/{name}", methods=["GET", "HEAD"], include_in_schema=False)
async def city_tools_data(name: str):
    """Registered before the page's own route, so this is the only way into tools/: named results files only."""
    if name not in TOOLS_DATA:
        return Response("Not found", status_code=404)
    return _send(_file_in(CITY_TOOLS_DIR, name))


K2_MEDIA_DIR = HOME_MEDIA_DIR  # Khadijah 2's own loops (CL-363), the one setting (util.home_media)
K2_LIGHTS = ("day", "night")
_K2_PLACE = re.compile(r"[a-z]{2,20}")


def _k2_backdrops():
    """Khadijah 2's own loops as {place: {light: file}} (R-PRV-31), from config.json
    "backdrops" as its Settings page's media step writes it; {} when none."""
    import json

    try:
        path = personal.settings_path(PROJECT_ROOT)
        with open(path, encoding="utf-8-sig") as fh:
            entry = json.load(fh).get("backdrops")
    except (OSError, ValueError, AttributeError):
        return {}
    found = {}
    for place, lights in (entry.items() if isinstance(entry, dict) else ()):
        if not isinstance(place, str) or not _K2_PLACE.fullmatch(place):
            continue
        for light in K2_LIGHTS:
            item = lights.get(light) if isinstance(lights, dict) else None
            name = item.get("file") if isinstance(item, dict) else None
            if home_media.safe_clip_name(name) and _file_in(K2_MEDIA_DIR, name):
                found.setdefault(place, {})[light] = name
    return found


K2_TITLE_MAX = place_media.TITLE_MAX  # letters of a saved "Name shown over" name


def _k2_titles():
    """Khadijah 2's saved "Name shown over" names as {place: name} (R-PRV-50), from config.json
    "backdrops" as its Settings page saves them beside the two lights; read at each call. Only a
    non-blank text is taken, cut to K2_TITLE_MAX letters; a place with no saved name is left out,
    so it keeps the words it shows now. {} when none."""
    import json

    try:
        path = personal.settings_path(PROJECT_ROOT)
        with open(path, encoding="utf-8-sig") as fh:
            entry = json.load(fh).get("backdrops")
    except (OSError, ValueError, AttributeError):
        return {}
    found = {}
    for place, lights in (entry.items() if isinstance(entry, dict) else ()):
        if not isinstance(place, str) or not _K2_PLACE.fullmatch(place):
            continue
        title = lights.get("title") if isinstance(lights, dict) else None
        if isinstance(title, str) and title.strip():
            found[place] = " ".join(title.split())[:K2_TITLE_MAX].strip()
    return found


K2_SUB_MAX = 120  # letters of a saved "Line under it" (CL-372, R-PRV-66)


def _k2_subs():
    """Khadijah 2's saved "Line under it" words as {place: words} (CL-372, R-PRV-66), from
    config.json "backdrops" beside the two lights, as the Settings page saves them ("sub"); read
    at each call. Only a non-blank text is taken, cut to K2_SUB_MAX letters; a place with none is
    left out, so it keeps its own line under. {} when none."""
    import json

    try:
        path = personal.settings_path(PROJECT_ROOT)
        with open(path, encoding="utf-8-sig") as fh:
            entry = json.load(fh).get("backdrops")
    except (OSError, ValueError, AttributeError):
        return {}
    found = {}
    for place, lights in (entry.items() if isinstance(entry, dict) else ()):
        if not isinstance(place, str) or not _K2_PLACE.fullmatch(place):
            continue
        sub = lights.get("sub") if isinstance(lights, dict) else None
        if isinstance(sub, str) and sub.strip():
            found[place] = " ".join(sub.split())[:K2_SUB_MAX].strip()
    return found


PAGE_WORDS_MAX = 300  # letters of one saved page word or line
PAGE_WORD_TEXTS = ("city_section", "theater_title", "coming_soon_title", "title_line", "sports_empty",
                   "home_place")
PAGE_WORD_TABLES = ("clip_captions", "node_replies", "node_excerpts", "menu_places", "local_source_labels",
                    "node_labels")


def _page_text(value):
    """One saved word or line made safe for the page: one line, no < or >, cut; "" when not text."""
    if not isinstance(value, str):
        return ""
    return " ".join(value.replace("<", "").replace(">", "").split())[:PAGE_WORDS_MAX].strip()


def _page_words():
    """The words his page shows for his own footage and places (separation batch 6), from config.json
    "page_words", read at each call: the texts in PAGE_WORD_TEXTS and the {name: text} tables in PAGE_WORD_TABLES
    ("clip_captions" holds {clip: {"place", "sub"}}). Blank or odd entries are left out, so the page shows its
    plain words there. {} when none."""
    import json

    try:
        path = personal.settings_path(PROJECT_ROOT)
        with open(path, encoding="utf-8-sig") as fh:
            raw = json.load(fh).get("page_words")
    except (OSError, ValueError, AttributeError):
        return {}
    raw = raw if isinstance(raw, dict) else {}
    out = {key: _page_text(raw.get(key)) for key in PAGE_WORD_TEXTS if _page_text(raw.get(key))}
    for key in PAGE_WORD_TABLES:
        table = {}
        for name, value in (raw.get(key).items() if isinstance(raw.get(key), dict) else ()):
            if key == "clip_captions":  # {clip: {"place", "sub"}}
                value = ({part: _page_text(value.get(part)) for part in ("place", "sub") if _page_text(value.get(part))}
                         if isinstance(value, dict) else {})
            else:
                value = _page_text(value)
            if isinstance(name, str) and value:
                table[name] = value
        if table:
            out[key] = table
    return out


def _whatsapp_on():
    """Whether WhatsApp is switched on: config.json "whatsapp_enabled" is true (separation fix 11), read at each
    call. Only that setting is read; False when it is missing, not true or the file cannot be read."""
    import json

    try:
        path = personal.settings_path(PROJECT_ROOT)
        with open(path, encoding="utf-8-sig") as fh:
            return json.load(fh).get("whatsapp_enabled") is True
    except (OSError, ValueError, AttributeError):
        return False


def _own_cards():
    """The cards from your own tools folder (util/tool_cards.py) for the page, without the account
    each names (the report route reads that on the server). A card naming an account is left out
    while that account cannot run (tool_cards.missing_note) or, for a money card
    (tool_cards.needs_money), while money is switched off, so the
    page never draws it and nothing answers to it. The usage cards of the other AIs follow
    (services/ai_usage.py)."""
    from services import ai_usage

    money = features.enabled("money")

    def shown(card):
        account = card.get("account")
        if not account:
            return True
        off = tool_cards.needs_money(card) and not money
        return not off and not tool_cards.missing_note(account)

    return [{key: value for key, value in card.items() if key != "account"}
            for card in tool_cards.read_cards(PROJECT_ROOT) if shown(card)] + ai_usage.cards()


@router.api_route("/city/home/template-config.js", methods=["GET", "HEAD"], include_in_schema=False)
async def city_template_config():
    """What the personal assistant template reads before the page's own code (services/city_template.py): the setup
    as one script line, or null on an install that is not the template. Registered before the page's own route.
    Khadijah 2 (CL-363): also its own loops by place and light, window.K2_BACKDROPS, for its page's own piece, and
    (CL-368, R-PRV-50) the names saved over each place, window.K2_TITLES, and (CL-372, R-PRV-66)
    the lines saved under them, window.K2_SUBS. Batch 6: the words for his footage and places, window.PAGE_WORDS.
    Fix 11: whether WhatsApp is on, window.WA_ON (the menu says "Off" under it when not). The cards
    from your own tools folder: window.OWN_CARDS (own-cards.js adds them)."""
    import json

    text = (city_template.script(media_dir=CITY_ASSETS_DIR)
            + "\nwindow.K2_BACKDROPS = " + json.dumps(_k2_backdrops()) + ";\n"
            + "window.K2_TITLES = " + json.dumps(_k2_titles()) + ";\n"
            + "window.K2_SUBS = " + json.dumps(_k2_subs()) + ";\n"
            + "window.PAGE_WORDS = " + json.dumps(_page_words()) + ";\n"
            + "window.WA_ON = " + json.dumps(_whatsapp_on()) + ";\n"
            + "window.OWN_CARDS = " + json.dumps(_own_cards()) + ";\n")
    return Response(text, media_type=_TYPES[".js"], headers=_NO_CACHE)


@router.api_route("/city/own-card-logo/{tool}/{name}", methods=["GET", "HEAD"],
                  include_in_schema=False)
async def city_own_card_logo(tool: str, name: str):
    """A card picture from your own tools folder: only what util/tool_cards.py allows (PNG)."""
    return _send(tool_cards.logo_file(PROJECT_ROOT, tool, name))


@router.api_route("/city/k2-media/{path:path}", methods=["GET", "HEAD"], include_in_schema=False)
async def city_k2_media(path: str):
    """Khadijah 2's own loops (K2_MEDIA_DIR, CL-363): video and picture files only."""
    if os.path.splitext(path)[1].lower() not in ASSET_TYPES:
        return Response("Not found", status_code=404)
    return _send(_file_in(K2_MEDIA_DIR, path))


# The SETTINGS button (CL-364, R-PRV-36): opens the setup page in settings mode through its own
# launcher (settings_page/open-settings.ps1), never the Setup window. Nothing is
# taken from the request: the command is fixed. It is started through cmd's start, so it is not a
# child of this server, and the restart that applies a Save never closes its window. The launcher
# and its page live in settings_page since the folder layout job (step E).
import subprocess  # noqa: E402

from fastapi import Request  # noqa: E402

from routes.security import same_origin_local  # noqa: E402

K2_SETTINGS = os.path.join(PROJECT_ROOT, "settings_page", "open-settings.ps1")
# The replies; {name} is the saved assistant name (settings.ASSISTANT_NAME, separation fix 2), put in by _k2_reply().
K2_SETTINGS_OPENED = {"ok": True, "note": "Settings opens in your browser in a moment. Save "
                                          "there, and {name} restarts with your changes."}
K2_SETTINGS_MISSING = {"ok": False, "note": "The Settings launcher for {name} is missing, so "
                                            "Settings cannot open."}
K2_SETTINGS_FAILED = {"ok": False, "note": "Settings could not be started. Try again in a moment."}


def _k2_reply(reply):
    """One of the replies above with the saved assistant name in it."""
    import settings

    return dict(reply, note=reply["note"].replace("{name}", settings.ASSISTANT_NAME))


def _k2_powershell():
    root = os.environ.get("SystemRoot") or r"C:\Windows"
    return os.path.join(root, "System32", "WindowsPowerShell", "v1.0", "powershell.exe")


@router.post("/api/k2-settings/open", include_in_schema=False)
async def k2_settings_open(request: Request):
    """Start the Settings launcher; this computer's own page only."""
    if not same_origin_local(request):
        return Response(status_code=403)
    # One page: the program's own launcher, never a copy of it from the personal tools folder.
    launcher = [K2_SETTINGS]
    if not os.path.isfile(launcher[0]):
        return _k2_reply(K2_SETTINGS_MISSING)
    try:
        subprocess.Popen(
            ["cmd", "/c", "start", "", _k2_powershell(), "-NoProfile", "-ExecutionPolicy",
             "Bypass", "-File", *launcher],
            cwd=PROJECT_ROOT, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            env={**os.environ, "ASSISTANT_PROJECT_ROOT": PROJECT_ROOT})
    except OSError:
        return _k2_reply(K2_SETTINGS_FAILED)
    return _k2_reply(K2_SETTINGS_OPENED)


@router.api_route("/city/home/{path:path}", methods=["GET", "HEAD"], include_in_schema=False)
async def city_home(path: str):
    if path in ("", "index.html"):
        page = _file_in(CITY_HOME_DIR, "index.html")
        return _send(page, {"X-Frame-Options": "DENY", "Referrer-Policy": "no-referrer"})
    if path == "assistant.ico" and head_icon():  # the page's tab icon follows the pick
        return _send(head_icon())
    return _send(_own_logo(path) or _file_in(CITY_HOME_DIR, path))


@router.api_route("/city/assets/{path:path}", methods=["GET", "HEAD"], include_in_schema=False)
async def city_assets(path: str):
    if os.path.splitext(path)[1].lower() not in ASSET_TYPES:
        return Response("Not found", status_code=404)
    return _send(_file_in(CITY_ASSETS_DIR, path))


@router.api_route("/city/bridge/{name}", methods=["GET", "HEAD"], include_in_schema=False)
async def city_bridge(name: str):
    if not _BRIDGE_NAME.fullmatch(name):
        return Response("Not found", status_code=404)
    return _send(_file_in(CITY_BRIDGE_DIR, name))
