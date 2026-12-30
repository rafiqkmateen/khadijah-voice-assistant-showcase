"""Mutable process-wide state, in one place. Everything here is shared by design: one active page, one set of
conversations, one portfolio run at a time. The two names that are re-assigned (TASKS_INFO, active_conn) are read as
`appstate.NAME`; the rest are mutated in place and may be imported by name."""

import asyncio
import secrets
import subprocess
from collections import OrderedDict, deque
from dataclasses import dataclass, field
from typing import Optional

from settings import DEFAULT_MODEL_KEY

TASKS_INFO = []  # tasks shown on the page and listed in the system prompt (rebuilt by refresh_tasks)
active_conn = None  # the newest page's connection: {"ws", "cancel", "replaced", "opened", "face"}


GREETED_SESSIONS = set()  # sessions that already heard the task count in a greeting
conversations = {}  # session id -> that page's messages so far, oldest first; dropped when the page closes
routing = {  # "shown" is the model the page's badge was last told, None before it has been told one
    "active": DEFAULT_MODEL_KEY,
    "auto": True,
    "last_msg": 0.0,
    "cap_notified": False,
    "shown": None,
}
screen_pending: dict[str, tuple[str, float, tuple]] = {}  # session -> (what was asked, when, the screens it asked about) while the assistant waits to hear which screen it may look at
open_pending: dict[str, tuple[list, float]] = {}  # session -> (the nodes offered, when) while the assistant waits to hear which node was meant
auto_upgrades: deque = deque()  # timestamps of automatic Sonnet upgrades
classifier_calls: deque = deque()  # timestamps of classifier calls
tavily_hits = deque()
tavily_told = {"sessions": set(), "month": None}  # once-only spoken notices
market_cache = {}  # timeframe -> (made_at, cleaned html); memory only, never written to a file or log
market_state = {"running": False, "last_run": 0.0}
market_render_events = {}  # run id -> asyncio.Event, set when the page reports the report is rendered
background_tasks = set()  # keeps fire-and-forget tasks alive until they finish
wa_queue = []  # wa_message broadcasts held while no page is connected; replayed in order on reconnect
WA_QUEUE_MAX = 10


# --- State of the background services (stage 6: one dataclass each, mutated in place, imported by name) ---
@dataclass
class WhatsAppState:
    """token: per-run secret shared with the bridge. proc: the bridge process. recent: the 20 newest chats, chatId -> name."""

    token: str = field(default_factory=lambda: secrets.token_hex(16))
    proc: Optional[subprocess.Popen] = None
    recent: OrderedDict = field(default_factory=OrderedDict)
    paused_until: float = 0.0  # time.monotonic() deadline of a backup pause (CL-079); 0.0 means not paused
    link_ran: bool = False  # the link check at start (services.whatsapp.ensure_linked) has run this start
    link_result: Optional[dict] = None  # its last answer, {"state", "reason"}; the health part reads it


@dataclass
class AuditCache:
    """The last Local Storage Auditor result (data) and when it was made (t)."""

    t: float = 0.0
    data: Optional[dict] = None


@dataclass
class UsageScrapeState:
    """task: the running claude_usage_scrape.py run, if any. last_start: when the last one began."""

    task: Optional[asyncio.Task] = None
    last_start: float = 0.0


@dataclass
class DigestCache:
    """The finished local digest for one day (key is the date)."""

    t: float = 0.0
    key: str = ""
    data: Optional[dict] = None


@dataclass
class CalendarCache:
    """The merged calendar feeds. fail_until: after a feed failure the old cache is served until this time."""

    timestamp: float = 0
    events: list = field(default_factory=list)
    days: int = 0  # how many days ahead the cached events reach
    fail_until: float = 0.0


@dataclass
class CinemaState:
    """The cinema showings: the last good result (data), when it was read (t) and when it stops being shown again
    (expires); running and last_run keep it to one page read at a time."""

    t: float = 0.0
    expires: float = 0.0
    data: Optional[dict] = None
    running: bool = False
    last_run: float = 0.0
    synopses: dict = field(default_factory=dict)  # a page's own synopsis -> its English (asked for by a cinema add-on)
    posters: dict = field(default_factory=dict)  # poster pictures: poster id -> (content type, bytes); replaced by each read
    asked_for: Optional[tuple] = None  # what data was read for (cinema.kept_for); None: nothing chosen


@dataclass
class CleanerState:
    """The last Storage cleaner preview: its id (scan_id), when it was made (t) and its items by id. The items hold the
    paths; the page only ever sees the ids, and a preview can be deleted from once."""

    scan_id: str = ""
    t: float = 0.0
    items: dict = field(default_factory=dict)


@dataclass
class ReaState:
    """One Reverse Engineer teardown at a time. last_url/last_result are what the card shows on reopen, without a fresh
    read of the target site; the address there is the cleaned one, and last_cleaned says that the cleaning
    changed it, so it is not the page's own. named_url is the page named last, as it is handed to
    the browser: what "run that again" opens ("" when it is not known, None while the address of
    "this page" is looked up). It is held in memory only and never said, shown, saved or logged."""

    running: bool = False
    last_run: float = 0.0
    last_url: str = ""
    last_cleaned: bool = False
    last_result: Optional[dict] = None
    named_url: Optional[str] = field(default="", repr=False)


wa = WhatsAppState()
audit_cache = AuditCache()
usage_scrape = UsageScrapeState()
digest_cache = DigestCache()
calendar_cache = CalendarCache()
cinema = CinemaState()
# The Coming Soon list, kept the same way (its synopses table is not used: cinema's is shared).
coming_soon = CinemaState()
cleaner = CleanerState()
rea_state = ReaState()
machine = {"ok": False, "note": "not sampled yet"}  # latest sample; updated in place under telemetry's lock
# What the live page drew, sent by it on connect: [{id, label, voice}]. graph-nodes.js is the one node registry, so
# the server keeps no list of its own and only remembers what the page told it; the "open <node>" voice command
# (voice\commands.py) matches against this. Mutated in place, so it may be imported by name.
page_nodes = []
# The menu sections the page drew (Home, the groups, Calendar, Tasks, WhatsApp): [{id, label}], sent with the nodes. The "open <section>"
# voice command (voice\commands.py) matches against this, so the page stays the one registry here too.
page_sections = []
