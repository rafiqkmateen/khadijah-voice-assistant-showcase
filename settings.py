"""Everything you may want to edit: identity, model routing, speech pacing, search, notes, portfolio script and the
local-only security constants. Importing this module reads no files and does nothing; values that come from config.json
(API keys, your name, the assistant's name, tasks folder) are filled in by load() at startup and are read as `settings.NAME`.
Which optional parts are on and where you live are answered by features.py."""

import logging
import os
import re
from datetime import datetime
from zoneinfo import ZoneInfo

import llm
from llm import openai_style
from services import chrome_debug, city_records
from services.cinema_record import RecordError, film_link_start
from util import home_media, live_data, personal, run_mode
from util.config_loader import load_config
from util.setup_kind import is_template
from util.tool_ticks import tool_on

log = logging.getLogger("assistant.settings")

PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))  # the folder that holds server.py
FRONTEND_DIR = os.path.join(PROJECT_ROOT, "frontend")
# Everything the server writes while it runs (the settings file, notes) lives under DATA_DIR, inside the install
# folder. It is created when first needed and is never shipped.
# Every place below is inside the install. While the old switch file config\live-data.json is there she stops with an
# error (util.live_data): some parts never followed it, so it would split her data (CL-392).
LIVE_DATA_ROOT = live_data.root(PROJECT_ROOT)
DATA_DIR = run_mode.data_dir(PROJECT_ROOT, live_data.place(PROJECT_ROOT, "data"))  # KHADIJAH_DATA_DIR: test runs
# The home page's picture or video folder. A template: by default a folder named home-media inside the install
# folder, which need not exist. data\config.json "home_media_live_dir" points it elsewhere (util.home_media, the one
# small read this import makes). The old KHADIJAH_HOME_MEDIA_DIR environment variable is for the old app and not read.
DEFAULT_HOME_MEDIA_DIR = os.path.join(PROJECT_ROOT, home_media.DEFAULT_NAME)
HOME_MEDIA_DIR = home_media.media_dir(PROJECT_ROOT)

# Semantic Versioning (MAJOR.MINOR.PATCH); 1.0.0 is the first numbered release. Bump PATCH for a fix,
# MINOR for a new feature, MAJOR for a breaking change. CHANGELOG.md holds the history.
VERSION = "1.1.0"
BUILD_START_DATE = "2026-11-01"


# --- Assistant identity ---
# The assistant's name is config.json's "assistant_name" (first_run.py asks for it). When it has none, the assistant is
# called DEFAULT_ASSISTANT_NAME. Shown on screen (in capitals) and in the prompt. Read the live value as
# settings.ASSISTANT_NAME: load() replaces it at startup.
DEFAULT_ASSISTANT_NAME = "Assistant"
ASSISTANT_NAME_MAX_CHARS = 40

# Editable. Any short message that matches "Hey <name>" or one of these (accent-tolerant, see is_activation) counts as an
# activation.
EXTRA_ACTIVATION_PHRASES = ("activate",)

# Filled by _set_identity(); the two lists are changed in place, so a module that imported them by name sees the new ones.
# NAME_VARIANTS holds spellings speech recognition makes of the name; there are none unless code adds them.
ASSISTANT_NAME = DEFAULT_ASSISTANT_NAME
NAME_VARIANTS = []
ACTIVATION_PHRASES = []
CANONICAL_ACTIVATION = ""  # "Hey <name>": what the system prompt and chat.py expect; the page keeps no copy of it
# config.json "extra_wake_words": other names a spoken command may start with, besides the assistant's own ("<word>, switch
# to Sonnet"); voice/commands.py reads it. Empty unless config.json gives some; load() fills it (_wake_words).
EXTRA_WAKE_WORDS = []
WAKE_WORD_MAX_CHARS = 40


_warned = set()


def _warn(key, problem):
    """One warning per bad config.json key for the life of the process."""
    if key not in _warned:
        _warned.add(key)
        log.warning("config.json: %s %s (ignored)", key, problem)


def _text(cfg, key, fallback):
    """cfg[key] when it is non-blank text, else the fallback; an empty text or null counts as not set, and a value that is
    not text is reported once."""
    value = cfg.get(key)
    if isinstance(value, str) and value.strip():
        return value
    if value is not None and not isinstance(value, str):
        _warn(f'"{key}"', "is not text")
    return fallback


def assistant_name_from(cfg):
    """The assistant's name from a config dict: its "assistant_name", trimmed, or DEFAULT_ASSISTANT_NAME."""
    raw = _text(cfg, "assistant_name", "")
    name = " ".join(raw.split())[:ASSISTANT_NAME_MAX_CHARS]
    return name or DEFAULT_ASSISTANT_NAME


def _set_identity(name):
    global ASSISTANT_NAME, CANONICAL_ACTIVATION
    ASSISTANT_NAME = name
    phrases = [f"Hey {name}", *EXTRA_ACTIVATION_PHRASES]
    for variant in NAME_VARIANTS:  # add "Hey <variant>" unless it is already there
        phrase = f"Hey {variant}"
        if phrase.lower() not in (p.lower() for p in phrases):
            phrases.append(phrase)
    ACTIVATION_PHRASES[:] = phrases
    CANONICAL_ACTIVATION = phrases[0]


_set_identity(DEFAULT_ASSISTANT_NAME)  # the values before load(), for anything that runs before startup
ACTIVATION_MAX_WORDS = 6  # longer messages are never an activation
ACTIVATION_SIMILARITY = 0.75  # difflib ratio needed for a "close enough" match
ACTIVATION_LOG = os.path.join(DATA_DIR, "activation-heard.txt")
ACTIVATION_LOG_MAX_LINES = 200

# Voice "open <node>" (voice\commands.py): when the spoken name matches no node by its letters, the node whose name is closest by
# spelling or by sound still counts if it scores at least OPEN_NODE_FUZZY_MIN (a difflib ratio, 0 to 1) and beats the runner-up by
# OPEN_NODE_FUZZY_MARGIN, so "Network Docter" still opens Network Doctor. Ordinary phrases ("open the cinema") score under 0.7.
OPEN_NODE_FUZZY_MIN = 0.80
OPEN_NODE_FUZZY_MARGIN = 0.10
# Below that it does not guess, it asks: a name that scores at least OPEN_NODE_ASK_MIN against one node, with a lead of at least
# OPEN_NODE_ASK_LEAD over the runner-up (or two or three nodes too close to tell apart), gets "Did you mean <node>?" and the next
# message is read as the answer for ASK_BACK_SECONDS (voice\commands.py parse_pick, services\chat.py _open_answer). Ordinary phrases
# ("open the weather", "open the Claude website") score under 0.72, so they still go straight to the model.
OPEN_NODE_ASK_MIN = 0.72
OPEN_NODE_ASK_LEAD = 0.15
ASK_BACK_SECONDS = 120

# --- Model routing (decided in Python; edit the values below) ---
MODELS = llm.MODELS  # the only allowed models (defined once in llm/client.py, with their prices)
DEFAULT_MODEL_KEY = "haiku"
SONNET_EFFORT = "medium"  # Opus too
SONNET_MAX_TOKENS = 1500  # Opus too; their thinking comes out of this
AUTO_HEAVY_MAX_PER_HOUR = 10
ORACLE_MAX_PER_HOUR = 6  # Great Debate runs per rolling hour (each run is up to nine Haiku calls)
ASK_MAX_PER_HOUR = 30  # small questions from the cards (Flush's Ask, Brief me) per rolling hour
CLASSIFIER_MAX_PER_HOUR = 60
CLASSIFIER_TIMEOUT_SECONDS = 4
MODEL_IDLE_RESET_SECONDS = 5 * 60  # a manual pick (Sonnet, Opus, Gemini) returns to Haiku after this much silence
# picked by voice only; model routing never chooses or upgrades them. The four more AIs of
# llm/openai_style.py (ChatGPT, Grok, DeepSeek, Muse) are picked the way Gemini is.
MANUAL_MODEL_KEYS = ("sonnet", "opus", "gemini", *openai_style.BY_ID)
GEMINI_MAX_TOKENS = 1024  # thought tokens come out of this too (gemini-3.8-flash cannot turn thinking off)
GEMINI_THINKING_LEVEL = "low"  # low / medium / high; "minimal" is refused by gemini-3.8-flash
GEMINI_API_REVISION = ""  # optional Api-Revision header, e.g. "2026-05-20"; empty sends none
DEFAULT_MAX_TOKENS = 300  # haiku conversation settings, unchanged
REPLY_LOG_CHARS = 400  # the server log keeps this many characters of each model reply and summary (0 = length only)

# --- Web search: Tavily first, DuckDuckGo fallback (edit the values below) ---
SEARCH_PROVIDER = "tavily"
TAVILY_MAX_RESULTS = 5
TAVILY_TIMEOUT_SECONDS = 8
TAVILY_MAX_PER_HOUR = 30
TAVILY_MONTHLY_LIMIT = 900
TAVILY_URL = "https://api.tavily.com/search"
TAVILY_USAGE_FILE = os.path.join(DATA_DIR, "tavily-usage.json")

# A message with more than 40 words, or containing any of these phrases, is HARD.
HEAVY_TRIGGERS = [
    "outline",
    "draft",
    "write a",
    "script",
    "analyze",
    "compare",
    "plan",
    "strategy",
    "brainstorm",
    "step by step",
    "in detail",
    "explain how",
    "rewrite",
    "summarize this",
]

# Short regexes. A message under 8 words, or matching one of these, is EASY.
EASY_PATTERNS = [
    r"^(hi|hello|hey|good (morning|afternoon|evening))\b",
    r"\b(thanks|thank you|cheers)\b",
    r"\bwhat time\b|\bwhat(?:'s| is) the time\b",
    r"\bweather\b|\btemperature\b",
    r"\btasks?\b",
    r"^(what|who|when|where) (is|are|was|were)\b",
    r"\bhow (many|much|old|far|tall)\b",
    r"^(yes|no|ok|okay|sure|stop|cancel)\b",
]

THINK_HARD_PATTERN = re.compile(r"\bthink hard\b", re.I)


# city_digest.py, cartagena_digest.py: daily USD-to-local-currency snapshots for the digest card's
# trend line (a row a day, old ones dropped past RATE_HISTORY_KEEP_DAYS). Under DATA_DIR, unshipped.
FX_HISTORY_FILE = os.path.join(DATA_DIR, "fx-history.json")

# The person's own hand-edited events file (name, date, description). Not read today: no code opens
# it. No generic "any city's events" data source exists, so it was left for the person to fill in.
LOCAL_ACTIVITIES_FILE = os.path.join(DATA_DIR, "local-activities.json")

# city_extras.py, cartagena_extras.py: the local-news card's extra pages, only when config.json names
# them ("local_sources", "activities_source"; features.local_extras_config()). Read in debug Chrome.
LOCAL_EXTRAS_CACHE_SECONDS = 3600  # the news pages: read again about once an hour
LOCAL_EXTRAS_TIMEOUT_SECONDS = 60  # one page's whole read, page load included
LOCAL_ACTIVITIES_CACHE_SECONDS = 7 * 24 * 3600  # the activities page barely changes: read again about once a week
LOCAL_ACTIVITIES_RETRY_SECONDS = 600  # after a failed or empty read: try again after ten minutes, not a week

# The Local News card's own pages (Guide 13.7), read in the hidden browser by
# services/cartagena_extras.py: newspaper pages and a weekly activities list. Card-only: never
# reaches get_digest_data() or the WhatsApp brief. The cache and
# retry times are the LOCAL_* values above. The pages come only from config.json (load(), _digest_values()):
# "local_digest_papers" {"<card slot>": {"url", "href_regex"}} (a link is kept only when it matches the pattern; the
# slots the card reads are the ones services/cartagena_extras.py asks for) and "local_digest_activities" {"url",
# "keywords"}: a "url" says that the activities list is wanted. The list is the city's page in the Wikivoyage travel
# guide (services/travel_guide.py); only a "url" of that guide is itself read, and the keywords are no longer used.
# A slot not filled, or not usable, is left out: that page is not read and its list is empty.
LOCAL_DIGEST_PAPERS = {}
LOCAL_DIGEST_ACTIVITIES_URL = ""
LOCAL_DIGEST_ACTIVITIES_KEYWORDS = ()
CARTAGENA_EXTRAS_LIMIT = 8  # kept per newspaper, and of activities
CARTAGENA_ACTIVITIES_TIMEOUT_SECONDS = 60
# The digest reader's own values (services/cartagena_digest.py), also from config.json at load(): "local_digest_point"
# {"lat", "lon"} (the weather's point; blank, the "location" point), "local_digest_edition" {"hl", "gl", "ceid"} (the
# Google News edition its searches use; blank, US English), "local_digest_searches" {"news", "festivals", "dollar"}
# (blank, that search is not run) and "local_digest_press_language" (the language the AI is told the headlines are
# often in; blank, "another language"). More alert words and what the currency is called are the
# city record's (CITY_RECORD_ID below).
LOCAL_DIGEST_POINT = None  # (lat, lon) or None
LOCAL_DIGEST_EDITION_DEFAULT = {"hl": "en-US", "gl": "US", "ceid": "US:en"}
LOCAL_DIGEST_EDITION = dict(LOCAL_DIGEST_EDITION_DEFAULT)
LOCAL_DIGEST_SEARCHES = {"news": "", "festivals": "", "dollar": ""}
LOCAL_DIGEST_PRESS_LANGUAGE = ""


def live_card_heading(city):
    """The heading of the live local block the AI is given (services/cartagena_digest.py writes it, llm/prompt.py names
    it): the city in capitals, else LOCAL."""
    return f"REAL-TIME {(city or 'local').upper()} CONTEXT"

# Folder of markdown notes the assistant may search (notes.py creates it when missing). Nothing
# outside this folder is ever read.
NOTES_DIR = os.path.join(DATA_DIR, "notes")

# Which voice speaks replies: "omni" (default: a local OmniVoice server speaking in one sample recording - see
# PERSONAL_VOICE.md) or "elevenlabs" (the ElevenLabs service, the only backup; the setup wizard does not offer it, a key
# in config.json turns it on). load() below
# replaces this with config.json's "voice_engine" (set by first_run.py's setup wizard). The PERSONAL_VOICE_* paths below
# matter when VOICE_ENGINE is "omni" (the sample and the port); OMNIVOICE_* too.
VOICE_ENGINE = "omni"
PERSONAL_VOICE_DIR = live_data.place(PROJECT_ROOT, os.path.join("voice", "personal-voice"))  # the voice sample lives here, inside the install folder
PERSONAL_VOICE_SAMPLE = os.path.join(PERSONAL_VOICE_DIR, "sample.wav")  # words spoken in it: same name, .txt beside it
PERSONAL_VOICE_PORT = run_mode.helper_port(3102)
PERSONAL_VOICE_TIMEOUT_SECONDS = 30
OMNIVOICE_DIR = os.path.join(PROJECT_ROOT, "voice")  # the speech server runs from here; the sample is PERSONAL_VOICE_SAMPLE
OMNIVOICE_PYTHON = os.path.join(PROJECT_ROOT, ".venv-voice", "Scripts", "python.exe")  # OmniVoice's own environment, built once beside .venv
OMNIVOICE_SPEED = 0.65  # OmniVoice's own pace; below 1 is slower. It uses PERSONAL_VOICE_PORT too: only one local engine runs at a time

# What the voice engine is given in place of a word it says wrong (whole words, any case; see voice/tts.py's
# speak_as()). Only the speech changes; the text shown on screen is not touched. config.json "voice_speak_as" replaces
# this list when it is filled (load()); add your own entries there when you hear a name or word come out wrong, e.g.:
#   "voice_speak_as": {"Edinburgh": "ED-in-bur-ah"}
# The owner's own place words are in his config.json "voice_speak_as", not here (separation, 2026-12-15).
VOICE_SPEAK_AS = {
    "Khadijah": "Kadeejah",
    "Khadija": "Kadeejah",
    "Gemini": "Jemuhnye",  # was coming out wrong; standard pronunciation is JEM-uh-nye, 20-OCT-26
}

# Live portfolio check (editable). A local script is run as a black box that prints plain text; no model sees it.
MARKET_SCRIPT_NAME = "claude_market_query.py"
MARKET_SCRIPT = os.path.join(PROJECT_ROOT, "market", MARKET_SCRIPT_NAME)
MARKET_SCRIPT = personal.tool_file(  # your own copy first (a listed tool, separation step 14)
    PROJECT_ROOT, os.path.join("market", MARKET_SCRIPT_NAME)) or MARKET_SCRIPT

# 07-OCT-26: Webull Main/Crypto now go through the real, read-only Webull OpenAPI instead of
# the Playwright/claude.ai automation above -- no browser, no debug Chrome needed for those two.
# IBKR has no API key yet, so it (and the combined "all"/None check) still use MARKET_SCRIPT.
WEBULL_CARD_SCRIPT_NAME = "webull_card_report.py"
WEBULL_CARD_SCRIPT = os.path.join(PROJECT_ROOT, "market", WEBULL_CARD_SCRIPT_NAME)
MARKET_TIMEOUT_SECONDS = (
    190  # must exceed the script's own broker deadline (170 s, built from its poll loop in claude_market_query.py)
)
MARKET_MAX_OUTPUT_CHARS = 4000  # the plain-text fallback report is cut to this before it is shown
MARKET_MAX_RAW_CHARS = 240000  # script output is cut to this before it is parsed
MARKET_MAX_HTML_CHARS = 60000  # cleaned HTML above this falls back to escaped plain text
MARKET_MIN_INTERVAL_SECONDS = 20  # minimum gap between script runs
MARKET_CACHE_SECONDS = 300  # a result this young is shown again instead of re-running the script
MARKET_CACHE_MAX_ENTRIES = 10  # memory-only cache; oldest entries are dropped beyond this
MARKET_RENDER_WAIT_SECONDS = 5  # wait this long for the page to confirm the report is rendered


def market_completion_line():
    """Spoken once the portfolio report is on the screen; it ends with config.json's "user_address" when one is set."""
    return f"Analysis completed. I have rendered the updated tracking layout directly onto your screen{address_tail()}."

MARKET_AUTO_START_DEBUG_CHROME = True  # False: only say the hidden browser isn't running
MARKET_DEBUG_WAIT_SECONDS = chrome_debug.WAIT_SECONDS  # how long to wait for the port after starting Chrome
# False: no portfolio report opens a page. Only the Webull accounts are read, by WEBULL_CARD_SCRIPT, and the combined
# check adds up those two. load() sets it: False in a copy made by Setup.
MARKET_PAGE_READ = True

# Reverse Engineer node (Guide, "Reverse Engineer"): a website teardown read from the real page in the shared
# debug Chrome, the same way the cinema and portfolio checks are (services/rea.py, chrome_debug.py).
REA_NAV_TIMEOUT_MS = 30000  # how long a teardown waits for the target page to finish loading
REA_MIN_INTERVAL_SECONDS = 15  # minimum gap between teardown runs
REA_MAX_REQUESTS = 300  # safety cap on how many network requests one teardown inspects
# The real Reverse Engineer tool for programs and apps (services/rea_tool.py): the pinned version, the folders of
# Ghidra and Java it needs (both in the tools folder), the limit for one command, and where reports are saved.
REA_TOOL_VERSION = "6.8.0"
REA_GHIDRA_DIR = os.path.join(os.path.expanduser("~"), "tools", "ghidra_12.1.4_PUBLIC")
REA_JAVA_HOME = os.path.join(os.path.expanduser("~"), "tools", "jdk-21.0.13+9")
REA_TOOL_TIMEOUT_SECONDS = 300


def _reports_dir(cfg):
    """The folder program reports are saved in: under Downloads in a copy made by Setup, else
    under "Claude finished work"."""
    parent = "Downloads" if is_template(cfg) else "Claude finished work"
    return os.path.join(os.path.expanduser("~"), parent, "Reverse Engineer reports")


REA_REPORTS_DIR = _reports_dir({})  # load() sets it again, from config.json

# Port, profile, Chrome paths and launch flags: chrome_debug.py (review row 8c, finding 24).
# Cleaned script output that starts with one of these (case-insensitive) counts as a failure, whatever the exit code.
MARKET_ERROR_MARKERS = (
    "error:",
    "traceback",
    "could not locate",
    "could not connect",
    "not logged in",
    "login required",
    "timed out",
    "failed to",
)

MARKET_MIN_OUTPUT_CHARS = 40  # shorter cleaned output counts as a failure
MARKET_ERROR_NOTE_CHARS = 200

# In Theaters node (Guide 16.1): the showings still to come at the cinema set up in config.json ("cinema"). There is no
# default cinema. The times are read in the person's time zone.
SORTER_SHADOW = False  # the sorter's side-by-side run (R-SRT-12), off since CL-339; True records both answers
SORTER_SHADOW_LOG = os.path.join(DATA_DIR, "sorter", "shadow.jsonl")
CINEMA_CACHE_SECONDS = 1800 # a result this young is shown again, until its first showing starts
CINEMA_MIN_INTERVAL_SECONDS = 20  # minimum gap between page reads
CINEMA_TIMEOUT_SECONDS = 90  # the whole read, page load included
CINEMA_TRANSLATE_TIMEOUT_SECONDS = 25  # the Haiku call that puts a cinema add-on's synopses into English
CINEMA_RETRY_SECONDS = 120  # a result with an untranslated synopsis is shown this long, then read again
# Cinema add-ons (Guide 19.44): optional provider_*.py files that read one theater chain's own site. None is shipped.
CINEMA_PROVIDERS_DIR = os.path.join(PROJECT_ROOT, "services", "providers")

# Coming Soon node (Guide 16.2): films about to open, read only by a cinema add-on.
COMING_SOON_CACHE_SECONDS = 3600  # the list changes slowly: a result this young is shown again
COMING_SOON_TIMEOUT_SECONDS = 150  # the whole read, the add-on's every page included, and its one retry
COMING_SOON_RETRY_PAUSE_SECONDS = 3  # the wait before the one retry of a failed first read (a blank first page from the site)

# The cinema chain's own site (services/cinema.py, services/coming_soon.py), read in the hidden browser: the page, the
# showings that count (the format word, in the person's time zone), and the Coming Soon genres. The cache, interval and
# timeout values are the CINEMA_* and COMING_SOON_* ones already above. CINEMA_URL, CINEMA_FORMAT_WORD and
# COMING_SOON_GENRES are config.json "cinema_site" "showings_url", "format_word" and "genres", with "cinema"
# "theater_url", "format_word" and "genres" over them when those are filled (load(), _cinema_values()); blank, there is
# no cinema page to read, every showing counts and Coming Soon keeps every film. The chain's
# link prefixes, coming-soon page, name and format label come from config.json "cinema_site"
# (load(), _cinema_site()); the coming-soon page, when that has none, from "cinema"
# "coming_soon_url", where Setup saves it. A city record named by id then fills the blank ones
# (_fill_from_record()). Blank, a showing has no link, Coming Soon reads nothing and the card says
# "cinema" and no format word.
# The cinema's clock is its city record's zone, else config.json "timezone"'s (else UTC).
CINEMA_URL = ""  # the page whose showings are read
CINEMA_ORDER_URL_PREFIX = ""  # "cinema_site" "order_url_prefix": a time links to its film's page; only links starting so are kept
CINEMA_FORMAT_WORD = ""  # a showing counts when one of its format icons is named like this ("": every showing)
CINEMA_FORMAT_LABEL = ""  # "cinema_site" "format_label": the format word the card shows ("" shows none)
CINEMA_CHAIN_NAME = ""  # "cinema_site" "chain_name": the chain the card's notes name (cinema_chain())
CINEMA_UTC_OFFSET_HOURS = 0  # from "timezone" at load()
# That zone's name, the cinema's clock when its city record names none; "" (none, or unknown): UTC.
CINEMA_TIME_ZONE = ""
# config.json "city_record" "id": the city record (services/city_records.py) that fills the cinema
# values left blank here; "" when none is named (then each card's record is found by the host of
# its own page, CINEMA_URL or COMING_SOON_URL, and fills nothing here). Local News takes its
# alert_word and currency_words from it too; with no id, from the record on CINEMA_URL's host.
CITY_RECORD_ID = ""
# config.json "city_record" as it was saved, nothing worked out: services/cinema.py choice_for()
# says what of it is in force, for the record each cinema card reads with. While no record is in
# use for the cinema the times and "every showing" are set aside, never wiped; no translation holds
# all the same, and a kind of showing is told of on the card. None: nothing saved.
CINEMA_CITY_CHOICE = None
# The shipped record whose names of a page's parts are tried on a page that no record is for.
CINEMA_PARTS_RECORD = "cine-colombia"
CINEMA_MAX_DAYS = 6  # date tabs tried, starting with today, before giving up
CINEMA_SETTLE_TRIES = 20  # reads of a date's list before the last one is taken as it is
CINEMA_SETTLE_MS = 500  # pause between those reads
COMING_SOON_URL = ""  # "cinema_site" (else "cinema") "coming_soon_url": the list of films to come
# "cinema_site" "coming_soon_page_prefix": the page links a film only when its address starts so
COMING_SOON_PAGE_PREFIX = ""
# The sports card's teams (services/sports.py): config.json "sports_card_teams", a list of
# {"name", "path", "id", "league"} with optional "league_id" and "soft" (Highlightly's paths and ids). Changed in place
# by load(); empty, the card reads "sports_teams" instead. A team's division table comes from config.json
# "sports_card_divisions", {"<team name>": {"division": "...", "members": [...] or {...}, "short_names": {...}}}:
# load() puts "division", "members" ({"<abbreviation, or name for MLB and MLS>": "<label shown>"}) and "short_names"
# on that team; a team without them has no table.
SPORTS_CARD_TEAMS = []
# The place the daily digest searches and is written for (services/digest.py): config.json "local_digest_place", e.g.
# "City, Region, Country"; blank, the "location" city and country are used.
LOCAL_DIGEST_PLACE = ""
COMING_SOON_GENRES = ()  # the site's own genre names, as its filter writes them (): every film is kept
COMING_SOON_PAGES_AT_ONCE = 4  # film pages open together in the debug Chrome

# Pages the assistant may open in the default browser, by exact spoken name (lowercase).
# https URLs only. Add new entries here.
OPEN_SHORTCUTS = {
    "claude": "https://claude.ai",
    "anthropic console": "https://platform.claude.com/dashboard",
}

assert all(u.startswith("https://") for u in OPEN_SHORTCUTS.values()), "OPEN_SHORTCUTS must be https"

# ---- Local attack surface (08-OCT-26, review rows 1-2: findings #1, #2, #39) ------------------------------
# The server binds to 127.0.0.1 only, but any web page open in Chrome can still reach it with a cross-site
# fetch / form POST, or a WebSocket from a foreign origin. How these constants are used is described in security.py.
SERVER_PORT = run_mode.server_port(8340)  # KHADIJAH_PORT: test runs; the earlier app's port: it took over at the switchover, 2026-11-04
LOCAL_HOSTS = {f"localhost:{SERVER_PORT}", f"127.0.0.1:{SERVER_PORT}"}
LOCAL_ORIGINS = {f"http://{h}" for h in LOCAL_HOSTS}

PAGE_CSP = (
    "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
    # img-src also allows the OpenStreetMap tile hosts: Mission Planner's map (Leaflet, vendored at
    # frontend/city/home/parts/vendor/leaflet/ and served same-origin under script-src 'self' —
    # no script-src change needed)
    # draws these as its own L.tileLayer raster tiles, no API key. style-src's 'unsafe-inline' (already present,
    # for this project's other inline styles) is what lets Leaflet's JS position tiles/markers/panes with inline
    # style="" attributes; nothing extra was needed there either.
    "img-src 'self' data: blob: https://a.tile.openstreetmap.org https://b.tile.openstreetmap.org "
    "https://c.tile.openstreetmap.org; "
    "media-src 'self' data: blob:; font-src 'self'; "
    f"connect-src 'self' ws://localhost:{SERVER_PORT} ws://127.0.0.1:{SERVER_PORT}; "
    "frame-src 'self'; worker-src 'self' blob:; frame-ancestors 'none'; base-uri 'none'; object-src 'none'"
)

HIDE_TASKS = False  # False: your Tasks.md tasks show (True would hide them)

# --- Background services: every file path they read or write lives here ---
FACE_LIVE_PORT = run_mode.helper_port(3104)  # her live face service, loopback only
FACE_LIVE_REST_FRAME = 225  # the picture of her loop she rests on (second 9.0 at 25 a second; KF_REST_S in frontend\assistant-face.js)
FACE_LIVE_MIN_FPS = 23  # pictures a second the face must keep up (playback is 25); slower, and the loop is used for a while
# The face software is hand-built and about 10 GB, so it is shared, not copied: config.json's "face_live_root" names the folder that
# holds voice\face-live and sources\face (the earlier app's folder). With no root, load() leaves every path empty and the live face is off.
FACE_LIVE_DIR = ""  # the MuseTalk folder: its own Python (.venv), the code and models (repo)
FACE_LIVE_PYTHON = ""
FACE_LIVE_SCRIPT = os.path.join(PROJECT_ROOT, "voice", "face_live_server.py")
FACE_LIVE_MUSETALK_DIR = ""
FACE_LIVE_AVATAR_DIR = ""  # her loop, prepared once by MuseTalk
FACE_LIVE_MATTE = ""  # the cut-out of her loop
FACE_LIVE_MAKE_WEBM = ""  # gives the look's size, soft edge and shirt color
WA_SIDECAR_PORT = run_mode.helper_port(3101)  # the Baileys bridge (whatsapp-baileys/bridge.mjs), loopback only
WA_MAX_CHARS = 4000  # longest WhatsApp text taken in or sent out
WA_CONTACTS = os.path.join(DATA_DIR, "wa-contacts.json")  # chatId -> your own name for the contact
WA_LANG = os.path.join(DATA_DIR, "wa-lang.json")  # chatId -> the contact's reply language: detected (follows the messages, expires after 24 h) or set by hand (never expires), for inbound/outbound translation
WHISPER_DIR = os.path.join(DATA_DIR, "whisper-models")  # speech-to-text model files for WhatsApp voice notes, downloaded on first use
WA_VOICE_MAX_SECONDS = 300  # a voice note longer than this is shown as plain "[Voice note]", not transcribed
WA_VOICE_MAX_BYTES = 6000000  # the same for one bigger than this (about 6 MB)
LIMITS_FILE = os.path.join(DATA_DIR, "claude-limits.json")  # written by claude_usage_scrape.py
GEMINI_LIMITS_FILE = os.path.join(DATA_DIR, "gemini-limits.json")  # gemini_usage_scrape.py
CLEANER_RULES = os.path.join(live_data.place(PROJECT_ROOT, "conf"), "cleaner-rules.json")  # Storage cleaner: folders to offer, paths to protect
CLEANER_SCAN_SECONDS = 150  # the whole preview; a part still running at this point is shown as partial
CLEANER_PREVIEW_SECONDS = 600  # a preview can be deleted from for this long, then it needs a new scan
CLEANER_TEMP_MAX_AGE_SECONDS = 24 * 3600  # Temp items changed more recently than this are kept
BRIEFING_STATE = os.path.join(DATA_DIR, "briefing_state.json")  # the day the 7 AM briefing was last attempted
BRIEF_RATES_FILE = os.path.join(DATA_DIR, "brief-rates.json")  # not read today
# The Google News card's followed topics, local places, sources and saved searches (routes/news.py). Made from the setup answers
# (config.json "google_news") at start-up by services/news_follow.py; edit it to follow or unfollow something. A topic is
# {"name"} or {"name", "id"} (the id from its news.google.com/topics/<id> address); read on every request.
GOOGLE_NEWS_FOLLOW_FILE = os.path.join(DATA_DIR, "google-news-follow.json")
ASSISTANT_LOG = os.path.join(live_data.place(PROJECT_ROOT, "logs"), "assistant_server.log")  # the file logging_setup.py writes

# --- Security patch check (services/patch_check.py; Guide "Security patch check") ---
PATCH_CHECK_ENABLED = True  # weekly check for Node.js and Python package security patches
PATCH_CHECK_NOTIFY = True  # a finding is sent by WhatsApp only when true; on since the switchover (2026-11-04, the owner's go)
PATCH_CHECK_INTERVAL_DAYS = 7
PATCH_CHECK_STATE = os.path.join(DATA_DIR, "patch-check-state.json")  # when the weekly check last ran
SHUTDOWN_NOTICE_WHATSAPP = True  # the shutdown notice also goes by WhatsApp when true (CL-341)
PATCH_CHECK_HISTORY = os.path.join(DATA_DIR, "patch-check-history.json")  # past results, newest last
PATCH_CHECK_HISTORY_MAX = 20
# True: a found security fix is installed without asking (tests first, rolled back on any failure;
# CL-051). load() sets it: on only in a copy made by Setup, and only while SETUP_COPY_AUTO_UPDATE
# is True. Any other install installs nothing by itself, so it closes no other program (CL-370).
PATCH_AUTO_UPDATE = False
SETUP_COPY_AUTO_UPDATE = True  # editable: False, and a copy made by Setup only looks too
PATCH_SNAPSHOT_DIR = os.path.join(DATA_DIR, "patch-snapshots")  # the package list saved before each install
PATCH_NOTICE = os.path.join(DATA_DIR, "patch-update-notice.json")  # what she tells him; kept until a page has shown it
PATCH_NODE_LOCK = os.path.join(DATA_DIR, "node-update.lock")  # CL-062: present while the Node.js update helper runs, so two never run at once
PATCH_TEST_TIMEOUT_SECONDS = 1800  # the whole test suite, run after an install
USAGE_SCRAPE_SCRIPT = os.path.join(PROJECT_ROOT, "services", "claude_usage_scrape.py")
USAGE_SCRAPE_SCRIPT = personal.tool_file(  # your own copy first (a listed tool, separation step 14)
    PROJECT_ROOT, os.path.join("services", "claude_usage_scrape.py")) or USAGE_SCRAPE_SCRIPT
# the Gemini Usage card's reader of Google's page (services/gemini_usage.py runs it)
GEMINI_USAGE_SCRAPE_SCRIPT = os.path.join(
    PROJECT_ROOT, "services", "gemini_usage_scrape.py"
)
GEMINI_USAGE_SCRAPE_SCRIPT = personal.tool_file(  # your own copy first
    PROJECT_ROOT, os.path.join("services", "gemini_usage_scrape.py")) or GEMINI_USAGE_SCRAPE_SCRIPT
# On (2026-11-25): read the way Claude Usage is, in her own Chrome, which is hidden.
GEMINI_PAGE_READ = True


# Restart (the RESTART button next to STOP): the start script it opens again (start-assistant.bat in the install folder), and how long it
# waits after the shutdown so the old server's port is free.
RESTART_SCRIPT_CANDIDATES = (os.path.join(PROJECT_ROOT, "start-assistant.bat"),)
RESTART_DELAY_SECONDS = 6

# --- Mission Planner (routes/services missions.py) --------------------------------------------------------------
# Drone missions (a name, a date, a rough map point), a watched import folder, and the move into Missions\<date>\
# <mission name>\Photos|Video\. Nothing here is ever deleted: an import MOVES a file within this PC and a name
# already taken at the destination gets a number added, never overwritten.
MISSIONS_ROOT = live_data.place(PROJECT_ROOT, "Missions")  # organized mission folders are written under here
MISSIONS_STATE_FILE = os.path.join(DATA_DIR, "missions.json")  # missions + the remembered import folder
MISSIONS_DEFAULT_IMPORT_FOLDER = os.path.join(
    os.path.expanduser("~"), "Media to work on"
)  # first run only; after that the last folder actually used is remembered instead
MISSIONS_NAME_MAX = 120
MISSIONS_PHOTO_EXTENSIONS = (".jpg", ".jpeg", ".png", ".heic", ".dng")  # EXIF (GPS, capture time) read with Pillow
MISSIONS_VIDEO_EXTENSIONS = (
    ".mp4",
    ".mov",
    ".mxf",
    ".m4v",
    ".mkv",
    ".avi",
    ".mts",
    ".m2ts",
)  # no EXIF: matched by the file's modified date only (no video-metadata library is a project dependency)
MISSIONS_MAX_SCAN_FILES = 5000  # safety cap on one import scan
MISSIONS_GPS_MAX_KM = 50  # a file's GPS point must be this close to the mission's point to match by GPS
MISSIONS_DATE_WINDOW_DAYS_GPS = 3  # a GPS match is also sanity-checked against the mission date within this many days

# --- Values read from config.json (config_loader.py: anchored to the project folder, utf-8-sig, cached) ----------------
# load() runs once at startup (runtime.init_runtime). Read these as `settings.NAME`, never `from settings import NAME`,
# because they are filled in after import. An empty text or null in config.json counts as not set, so the blank
# config.json that ships with the package loads; the defaults below are what an unset key gives.
config = {}
ANTHROPIC_API_KEY = ""  # "" until the setup has run; runtime.init_runtime starts the server only with this or GEMINI_API_KEY
DEFAULT_USER_NAME = "the user"  # how the prompt refers to the person when config.json has no "user_name"
USER_NAME = DEFAULT_USER_NAME
USER_ROLE = ""  # config "user_role": what the person does; "" = the prompt says nothing about it
ASSISTANT_TAGLINE = ""  # config "assistant_tagline", e.g. "your favorite Golden Child": added to the "who are you" answer
USER_ADDRESS = ""  # config "user_address", e.g. "sir"; "" = spoken lines carry no form of address (see address_tail)
# Optional lines about the person for the system prompt (llm/prompt.py decides the wording).
USER_LANGUAGES = []  # config "user_languages", e.g. ["English", "Portuguese"] (a "English, Portuguese" text works too)
USER_ABOUT = ""  # config "user_about": a few words about the person, in their own words
USER_ABOUT_MAX_CHARS = 500
TASKS_DIR = ""  # "" also while Setup's Tasks tick is off: nothing is read or written
TASKS_SAVED_DIR = ""  # the saved tasks folder, ticked or not: the cleaner always protects it
TAVILY_API_KEY = ""  # optional; empty means DuckDuckGo only
GEMINI_API_KEY = ""  # optional; empty means "switch to Gemini" says it is not set up
# ChatGPT's, Grok's, DeepSeek's and Muse's keys by id (llm/openai_style.py); "" when not saved
MORE_AI_KEYS = {}


def address_tail():
    """", <address>" for the end of a spoken line ("Remember what, sir?"), or "" when config.json sets no form of address
    ("Remember what?")."""
    return f", {USER_ADDRESS}" if USER_ADDRESS else ""


def _name_spellings(cfg):
    """config "name_spellings": the other ways speech recognition spells the assistant's name ("Kadija"). Each is trimmed,
    at most WAKE_WORD_MAX_CHARS letters, no repeats; [] when the key is missing or is not a list. They wake her
    ("Hey Kadija"), and a spoken command may start with any of them."""
    raw = cfg.get("name_spellings")
    if not isinstance(raw, list):
        return []
    out = []
    for item in raw:
        if not isinstance(item, str):
            continue
        item = " ".join(item.split())[:WAKE_WORD_MAX_CHARS]
        if item and item.lower() not in (o.lower() for o in out):
            out.append(item)
    return out


def _languages(cfg):
    """config "user_languages" as a list of names: a list of texts, or one text split at commas, slashes, "and" or "or"."""
    raw = cfg.get("user_languages")
    if raw is None:
        return []
    if isinstance(raw, str):
        raw = re.split(r"\s*(?:,|/|;|\band\b|\bor\b)\s*", raw, flags=re.I)
    elif not isinstance(raw, list):
        _warn('"user_languages"', "is not a list of language names")
        return []
    names = []
    for item in raw:
        if not isinstance(item, str):
            _warn('"user_languages" entry', "is not text")
            continue
        item = " ".join(item.split())
        if item and item.lower() not in (n.lower() for n in names):
            names.append(item)
    return names


def _wake_words(cfg):
    """config "extra_wake_words" as a list of names (each trimmed, at most WAKE_WORD_MAX_CHARS letters, no repeats); [] when
    unset."""
    raw = cfg.get("extra_wake_words")
    if raw is None:
        return []
    if not isinstance(raw, list):
        _warn('"extra_wake_words"', "is not a list of names")
        return []
    names = []
    for item in raw:
        if not isinstance(item, str):
            _warn('"extra_wake_words" entry', "is not text")
            continue
        item = " ".join(item.split())[:WAKE_WORD_MAX_CHARS]
        if item and item.lower() not in (n.lower() for n in names):
            names.append(item)
    return names


# Step 12 of the separation: values config.json fills in place of the constants above. A blank or missing
# "voice_speak_as" keeps (or brings back) the constant, taken once, here. The cinema values have no such constant since
# batch 6: blank, they are blank (_cinema_values()).
_CODE_SPEAK_AS = dict(VOICE_SPEAK_AS)


def _speak_as(cfg):
    """config "voice_speak_as" ({"word": "how the voice should say it"}) with blank or non-text entries left out; the
    constant VOICE_SPEAK_AS when it is missing, empty or not a {...} block."""
    raw = cfg.get("voice_speak_as")
    if raw is not None and not isinstance(raw, dict):
        _warn('"voice_speak_as"', "is not a {...} block of words")
    out = {}
    for word, spoken in (raw.items() if isinstance(raw, dict) else ()):
        if isinstance(word, str) and isinstance(spoken, str) and word.strip() and spoken.strip():
            out[word.strip()] = spoken.strip()
        else:
            _warn('"voice_speak_as" entry', "is not a word and the text to say for it")
    return out or dict(_CODE_SPEAK_AS)


def _web_address(raw):
    """A saved web address with no spaces round it; "" for anything else."""
    raw = raw.strip() if isinstance(raw, str) else ""
    return raw if re.match(r"https?://\S+$", raw) else ""


def _cinema_values(cfg):
    """CINEMA_URL, CINEMA_FORMAT_WORD and COMING_SOON_GENRES: config "cinema_site" "showings_url", "format_word" and
    "genres", with "cinema" "theater_url", "format_word" and "genres" over them where filled; blank ones are "" and ()."""
    values = {"CINEMA_URL": "", "CINEMA_FORMAT_WORD": "", "COMING_SOON_GENRES": ()}
    for name, url_key in (("cinema_site", "showings_url"), ("cinema", "theater_url")):
        block = cfg.get(name)
        block = block if isinstance(block, dict) else {}
        values["CINEMA_URL"] = _web_address(block.get(url_key)) or values["CINEMA_URL"]
        word = block.get("format_word")
        if isinstance(word, str) and word.strip():
            values["CINEMA_FORMAT_WORD"] = word.strip().lower()  # matched against lower-case format names
        genres = block.get("genres")
        picked = tuple(g.strip() for g in genres if isinstance(g, str) and g.strip()) if isinstance(genres, list) else ()
        if picked:
            values["COMING_SOON_GENRES"] = picked
    return values


def _block(cfg, name):
    """config "name" as a {...} block ({} when it is missing or not one)."""
    raw = cfg.get(name)
    if raw is not None and not isinstance(raw, dict):
        _warn(f'"{name}"', "is not a {...} block")
    return raw if isinstance(raw, dict) else {}


def _plain_words(raw):
    return " ".join(raw.split()) if isinstance(raw, str) else ""


def _digest_values(cfg):
    """The digest reader's values from config "local_digest_*" (see LOCAL_DIGEST_PAPERS and LOCAL_DIGEST_POINT above);
    plain or blank for each one not filled or not usable."""
    papers = {}
    given = _block(cfg, "local_digest_papers")
    for slot, page in given.items():
        page = page if isinstance(page, dict) and re.fullmatch(r"[a-z0-9_]+", str(slot)) else {}
        url, pattern = _web_address(page.get("url")), page.get("href_regex")
        try:
            ok = url and isinstance(pattern, str) and pattern and re.compile(pattern)
        except re.error:
            ok = False
        if ok:
            papers[slot] = {"url": url, "href_regex": pattern}
    activities = _block(cfg, "local_digest_activities")
    url = _web_address(activities.get("url"))
    words = activities.get("keywords")
    words = tuple(w.strip().lower() for w in words if isinstance(w, str) and w.strip()) if isinstance(words, list) else ()
    point = _block(cfg, "local_digest_point")
    lat, lon = point.get("lat"), point.get("lon")
    numbers = all(isinstance(n, (int, float)) and not isinstance(n, bool) for n in (lat, lon))
    edition = _block(cfg, "local_digest_edition")
    edition = {k: edition.get(k).strip() for k in ("hl", "gl", "ceid")
               if isinstance(edition.get(k), str) and re.fullmatch(r"[A-Za-z0-9:\-]+", edition.get(k).strip())}
    searches = _block(cfg, "local_digest_searches")
    return {
        "LOCAL_DIGEST_PAPERS": papers,
        "LOCAL_DIGEST_ACTIVITIES_URL": url,
        "LOCAL_DIGEST_ACTIVITIES_KEYWORDS": words if url else (),
        "LOCAL_DIGEST_POINT": (lat, lon) if numbers and -90 <= lat <= 90 and -180 <= lon <= 180 else None,
        "LOCAL_DIGEST_EDITION": edition if len(edition) == 3 else dict(LOCAL_DIGEST_EDITION_DEFAULT),
        "LOCAL_DIGEST_SEARCHES": {k: _plain_words(searches.get(k)) for k in ("news", "festivals", "dollar")},
        "LOCAL_DIGEST_PRESS_LANGUAGE": _plain_words(cfg.get("local_digest_press_language")),
    }


_SITE_ADDRESSES = {"order_url_prefix": "CINEMA_ORDER_URL_PREFIX", "coming_soon_url": "COMING_SOON_URL",
                   "coming_soon_page_prefix": "COMING_SOON_PAGE_PREFIX"}
_SITE_WORDS = {"chain_name": "CINEMA_CHAIN_NAME", "format_label": "CINEMA_FORMAT_LABEL"}


def _cinema_site(cfg):
    """config "cinema_site": the chain's addresses (web addresses only) and words; "" for each one
    not filled. With no list of films to come there, it is "cinema" "coming_soon_url"."""
    block = cfg.get("cinema_site")
    block = block if isinstance(block, dict) else {}
    values = {name: _web_address(block.get(key)) for key, name in _SITE_ADDRESSES.items()}
    if not values["COMING_SOON_URL"]:  # the one typed in Setup
        values["COMING_SOON_URL"] = _web_address(_block(cfg, "cinema").get("coming_soon_url"))
    for key, name in _SITE_WORDS.items():
        raw = block.get(key)
        values[name] = " ".join(raw.split()) if isinstance(raw, str) else ""
    return values


def cinema_chain():
    """The chain the cinema notes name: config "cinema_site" "chain_name", else the plain word "cinema"."""
    return CINEMA_CHAIN_NAME or "cinema"


def _city_record_id(cfg):
    """config "city_record" "id" as text; "" when missing or blank. An odd one is kept: the card
    says so."""
    raw = _block(cfg, "city_record").get("id")
    return "" if raw is None else str(raw).strip()


def _fill_from_record():
    """Put the values of the record CITY_RECORD_ID names where the cinema settings are blank. A
    record that cannot be used fills nothing here, and the card says why."""
    if not CITY_RECORD_ID:
        return
    try:
        shipped, own = city_records.folders(PROJECT_ROOT)
        record = city_records.for_page(shipped, own, CITY_RECORD_ID, "").record
    except RecordError as why:
        _warn('"city_record"', f"cannot be used: {why}")
        return
    word = CINEMA_FORMAT_WORD or record.get("format_word", "").lower()
    labels = {site_word.lower(): label for site_word, label in record.get("filter", ())}
    soon = COMING_SOON_URL or record.get("coming_soon_url", "")  # the chain's list, city or not
    values = {
        # with no city it is the chain's site, not a cinema's page
        "CINEMA_URL": record.get("site_url", "") if record.get("city") else "",
        "CINEMA_ORDER_URL_PREFIX": record.get("order_url_prefix", ""),
        "CINEMA_FORMAT_WORD": word,
        "CINEMA_FORMAT_LABEL": labels.get(word, ""),
        "CINEMA_CHAIN_NAME": record.get("chain_name", ""),
        "COMING_SOON_URL": soon,
        "COMING_SOON_PAGE_PREFIX": film_link_start(soon, record.get("coming_soon_film_path")),
    }
    globals().update({name: value for name, value in values.items() if not globals()[name]})


def _zone_and_hours(cfg):
    """The name of config "timezone" (else "location" "timezone") and its hours from UTC today;
    ("", 0) when none is named or it is unknown."""
    place = cfg.get("location") if isinstance(cfg.get("location"), dict) else {}
    name = next((z.strip() for z in (cfg.get("timezone"), place.get("timezone")) if isinstance(z, str) and z.strip()), "")
    if not name:
        return "", 0
    try:
        hours = datetime.now(ZoneInfo(name)).utcoffset().total_seconds() / 3600
    except (KeyError, ValueError, OSError):  # an unknown zone name, or no zone data on this computer
        _warn('"timezone"', "is not a known time zone")
        return "", 0
    return name, int(hours) if hours == int(hours) else hours


def _sports_card_teams(cfg):
    """config "sports_card_teams" with every entry that is not a usable team left out ([] when there is none)."""
    raw = cfg.get("sports_card_teams")
    if raw is not None and not isinstance(raw, list):
        _warn('"sports_card_teams"', "is not a [...] list of teams")
    teams = []
    for team in raw if isinstance(raw, list) else ():
        usable = (isinstance(team, dict) and isinstance(team.get("name"), str) and team["name"].strip()
                  and isinstance(team.get("path"), str) and team["path"].startswith("/")
                  and isinstance(team.get("id"), int) and not isinstance(team.get("id"), bool)
                  and isinstance(team.get("league"), str))
        if usable:
            teams.append({k: v for k, v in team.items() if k in ("name", "path", "id", "league", "league_id", "soft")})
        else:
            _warn('"sports_card_teams" entry', "needs a name, a /path, a whole-number id and a league")
    divisions = _block(cfg, "sports_card_divisions")
    for team in teams:
        found = divisions.get(team["name"])
        if found is not None:
            _add_division(team, found)
    return teams


def _text_map(raw):
    """A [...] list of words as {word: word}, or a {...} block of words as it is; entries that are not text left out."""
    if isinstance(raw, list):
        raw = {w: w for w in raw if isinstance(w, str)}
    if not isinstance(raw, dict):
        return {}
    return {k.strip(): v.strip() for k, v in raw.items() if isinstance(v, str) and k.strip() and v.strip()}


def _add_division(team, found):
    """Put config "sports_card_divisions" "<team name>" on the team: its "division" name, "members" and "short_names";
    left off when there is no name or no member."""
    found = found if isinstance(found, dict) else {}
    name, members = _plain_words(found.get("division")), _text_map(found.get("members"))
    if not (name and members):
        _warn(f'"sports_card_divisions" "{team["name"]}"', "needs a division name and its members")
        return
    team.update(division=name, members=members, short_names=_text_map(found.get("short_names")))


def _set_face_paths(root):
    """Point the live face's paths at the shared face software under this root, or leave them empty when there is none."""
    global FACE_LIVE_DIR, FACE_LIVE_PYTHON, FACE_LIVE_MUSETALK_DIR, FACE_LIVE_AVATAR_DIR, FACE_LIVE_MATTE, FACE_LIVE_MAKE_WEBM
    if not root:
        FACE_LIVE_DIR = FACE_LIVE_PYTHON = FACE_LIVE_MUSETALK_DIR = FACE_LIVE_AVATAR_DIR = ""
        FACE_LIVE_MATTE = FACE_LIVE_MAKE_WEBM = ""
        return
    FACE_LIVE_DIR = os.path.join(root, "voice", "face-live")
    FACE_LIVE_PYTHON = os.path.join(FACE_LIVE_DIR, ".venv", "Scripts", "python.exe")
    FACE_LIVE_MUSETALK_DIR = os.path.join(FACE_LIVE_DIR, "repo")
    FACE_LIVE_AVATAR_DIR = os.path.join(FACE_LIVE_MUSETALK_DIR, "results", "v15", "avatars", "her_face")
    own = os.path.join(HOME_MEDIA_DIR, "face_alpha_b.mkv")  # a face film in the media folder wins
    FACE_LIVE_MATTE = own if os.path.isfile(own) else os.path.join(
        root, "sources", "face", "face_alpha_b.mkv")
    FACE_LIVE_MAKE_WEBM = os.path.join(root, "sources", "face", "make_face_webm.py")


def load():
    """Fill the config-derived values above, the assistant's name and its activation phrases included. Never raises for
    a key that is missing or empty: the blank config.json loads, and runtime.init_runtime says what the setup still needs."""
    global config, ANTHROPIC_API_KEY, USER_NAME, USER_ROLE, USER_ADDRESS, TASKS_DIR, TAVILY_API_KEY, GEMINI_API_KEY
    global USER_LANGUAGES, USER_ABOUT, ASSISTANT_TAGLINE
    global VOICE_ENGINE, TASKS_SAVED_DIR, REA_REPORTS_DIR, PATCH_AUTO_UPDATE, MARKET_PAGE_READ
    PATCH_AUTO_UPDATE = False  # stays so when config.json cannot be read (load_config raises)
    cfg = load_config()
    PATCH_AUTO_UPDATE = is_template(cfg) and SETUP_COPY_AUTO_UPDATE is True
    MARKET_PAGE_READ = not is_template(cfg)
    REA_REPORTS_DIR = _reports_dir(cfg)
    config = cfg
    ANTHROPIC_API_KEY = _text(cfg, "anthropic_api_key", "").strip()
    VOICE_ENGINE = _text(cfg, "voice_engine", "omni").strip().lower() or "omni"
    if VOICE_ENGINE not in ("omni", "elevenlabs"):  # "f5" and "personal" (F5-TTS) are gone: they fall back to OmniVoice
        VOICE_ENGINE = "omni"
    USER_NAME = " ".join(_text(cfg, "user_name", DEFAULT_USER_NAME).split())
    USER_ROLE = " ".join(_text(cfg, "user_role", "").split())
    USER_ADDRESS = " ".join(_text(cfg, "user_address", "").split())
    ASSISTANT_TAGLINE = " ".join(_text(cfg, "assistant_tagline", "").split())
    USER_LANGUAGES = _languages(cfg)
    USER_ABOUT = " ".join(_text(cfg, "user_about", "").split())[:USER_ABOUT_MAX_CHARS]
    TASKS_SAVED_DIR = _text(cfg, "obsidian_inbox_path", "").strip()
    TASKS_DIR = TASKS_SAVED_DIR if tool_on("tasks", cfg) else ""
    TAVILY_API_KEY = str(cfg.get("tavily_api_key") or "").strip()
    GEMINI_API_KEY = str(cfg.get("gemini_api_key") or "").strip()
    MORE_AI_KEYS.clear()
    MORE_AI_KEYS.update({a.id: str(cfg.get(a.key_name) or "").strip() for a in openai_style.AIS})
    _set_face_paths(_text(cfg, "face_live_root", "").strip())
    NAME_VARIANTS[:] = _name_spellings(cfg)
    _set_identity(assistant_name_from(cfg))
    EXTRA_WAKE_WORDS[:] = _wake_words(cfg)
    speak_as = _speak_as(cfg)
    VOICE_SPEAK_AS.clear()  # changed in place, like the lists above
    VOICE_SPEAK_AS.update(speak_as)
    globals().update(_cinema_values(cfg))
    globals().update(_cinema_site(cfg))
    globals()["CITY_RECORD_ID"] = _city_record_id(cfg)
    globals()["CINEMA_CITY_CHOICE"] = cfg.get("city_record")
    _fill_from_record()
    globals().update(zip(("CINEMA_TIME_ZONE", "CINEMA_UTC_OFFSET_HOURS"), _zone_and_hours(cfg)))
    SPORTS_CARD_TEAMS[:] = _sports_card_teams(cfg)  # changed in place: services/sports.py holds it by name
    place = cfg.get("local_digest_place")
    globals()["LOCAL_DIGEST_PLACE"] = " ".join(place.split()) if isinstance(place, str) else ""
    globals().update(_digest_values(cfg))
