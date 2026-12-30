"""The page's small server: this computer only, one person, one session (installer item 26).

One server for both of the page's modes. The public mode (public_mode.py) is the installer's setup
page: first-time setup, the plan page before the install, Settings of a plain install, the lookups,
and a Finish that saves publicly. The owner mode (owner_mode.py) is the owner's own Settings with
its private pieces; the mode is chosen once, in make_server (the owner's program has
config\\personal.json, see is_owner_folder), and never from which arguments arrived. This file keeps
what the modes share: the guard, the headers, the routes, the session's life and the launch.

Started by Setup (install.ps1) or the SETTINGS button's launcher (settings_page\\open-settings.ps1)
as `python settings_page\\page\\server.py --folder <folder> [--settings]`; public first-time
runs also take `--assistant-name`, `--plan-dir` (the plan page, before the install) and
`--planned` (after it). It listens on 127.0.0.1 on a free port the system picks (never one of the
assistant's, Network Doctor's or the private look server's ports, R-PRV-35, R-PRV-53), opens the
page by a link that works once (the guard) and waits. Exit 0: saved (or, for the plan page,
planned). Exit 3 (FALLBACK): no page was shown, or it was closed or left alone without a save;
the public first-time run then asks its typed questions instead; nothing was changed. Exit 6
(PART) and 7 (UNSURE), Settings only: see there. Exit 4
(CLOSED) and 5 (IDLE): the plan page was closed, or left alone for 30 minutes, before Install:
nothing is installed and the choices so far stay in the plan folder.

Routes: GET /start?t=pass, GET / and /static/..., GET /api/catalog, /api/places?q=,
/api/teams?league=, /api/cinemas, POST /api/check-key, /api/picture-name, /api/progress,
/api/plan-done, /api/sports-teams, /api/finish, /api/bye (the tab is unloaded: with no request
within GONE_SECONDS the page counts as closed, so a reload never ends the wait), and the two
uploads POST /api/backdrop and /api/assistant-photo. Every reply says no-store and carries a
content security policy that lets the page load only its own files. A refused upload's bytes are
read before the answer, so the page never loses it. What each route does is the mode's:
public_mode.py and owner_mode.py. A key is never in a reply, a log or a file.
"""

if __package__ in (None, ""):  # started as a file: load this folder as k2_setup_page
    import importlib.util as _iu
    import os as _os
    import sys as _sys

    _dir = _os.path.dirname(_os.path.abspath(__file__))
    if _sys.path and _os.path.normcase(_os.path.abspath(_sys.path[0] or ".")) == \
            _os.path.normcase(_dir):
        del _sys.path[0]  # this folder's own files are never top-level modules
    _spec = _iu.spec_from_file_location("k2_setup_page", _os.path.join(_dir, "__init__.py"),
                                        submodule_search_locations=[_dir])
    _pkg = _iu.module_from_spec(_spec)
    _sys.modules["k2_setup_page"] = _pkg
    _spec.loader.exec_module(_pkg)
    from k2_setup_page import server as _server

    _sys.exit(_server.main())

import argparse
import base64
import contextlib
import json
import os
import socket
import sys
import threading
import time
import urllib.parse
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

_HERE = os.path.dirname(os.path.abspath(__file__))

from . import choices, guard, k2_page, k2_save, keys, owner_mode, public_mode  # noqa: E402
from .owner_mode import SET_IN_CODE, set_in_code  # noqa: E402,F401  (kept here: tests read them)
from .public_mode import PLAN_ROOT_NAME, plan_folder_for  # noqa: E402,F401
import first_run  # noqa: E402  (its read-only helpers: the team answer's shape)
import personal_path  # noqa: E402  (util\personal.py: where this copy's settings file is)

FALLBACK = 3  # install.ps1 then runs the typed first_run.py questions
CLOSED = 4  # the plan page was closed before Install: nothing is installed
PART = 6  # Settings closed after a Save that kept a part, or whose end is not known
UNSURE = 7  # the same, stopped with Ctrl+C: the launcher then says it cannot tell
IDLE = 5  # the plan page was left alone for IDLE_SECONDS before Install: nothing is installed
# Khadijah's server, WhatsApp bridge, voice, live face and hidden browser, her look server and
# Network Doctor's own page: this page never listens on any of them (R-PRV-35, R-PRV-53)
HER_PORTS = (8340, 3101, 3102, 3104, 9322, 8399, 8765)
# The owner's second program's own five (the old add-on's layer map "ports", settings.py since step
# E): a page on one of them would be closed by that program's restart
K2_PORTS = (8350, 3111, 3112, 3114, 9332)
NEVER_PORTS = HER_PORTS + K2_PORTS
# The app's folder: the default of --folder only (the launcher names it). It is the folder this
# page sits in (settings_page/page/server.py, three levels down), never a fixed place (folder
# layout step E; R-PRV-65).
# No default place to read the first assistant's files from: unless --khadijah-folder is given the
# page reads none of hers (CL-369: the installed app depends on nothing outside itself).
K2_DIR = os.environ.get("ASSISTANT_PROJECT_ROOT") or os.path.dirname(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
KHADIJAH_DIR = ""
IDLE_SECONDS = 1800  # 30 minutes untouched and the page closes
# The page says goodbye (POST /api/bye) when its tab is really unloaded; with no request in
# this many seconds after it, the tab is gone and the wait ends. A reload's first request comes
# well inside it, so a reload never ends the wait.
GONE_SECONDS = 15
# Neither time closes the page while a Save runs. One that hangs holds it no longer than this:
# every loop of the owner's page at FFmpeg's own limit (15 minutes, k2_media), and half an hour.
SAVE_SECONDS = len(k2_page.PLACE_IDS) * len(k2_page.LIGHTS) * 900 + 1800
BODY_MAX = 300_000  # bytes of one request body
SPORTS_BODY = {"league", "key", "again"}  # POST /api/sports-teams takes these and no other
# A refused upload's bytes are read and dropped up to this many before the answer, so the page
# gets the answer and not a closed connection; a bigger one is answered, then closed.
DRAIN_MAX = 64 * 1024 ** 2
PHOTO_MAX = 15 * 1024 * 1024  # bytes of the assistant's photo (R-INS-68)
PICTURE_B64_MAX = 200_000  # characters of a backdrop's still (base64), R-INS-67
# /api/finish may carry a voice recording as base64 (choices.VOICE_MAX), plus the choices
FINISH_BODY_MAX = choices.VOICE_B64_MAX + 1_000_000
# /api/backdrop takes one photo or video's own bytes, streamed to disk a chunk at a time
BACKDROP_MAX = 4 * 1024 ** 3  # 4 GB: the media step uses only the first 30 seconds anyway
STATIC_DIR = os.path.join(_HERE, "static")
FILE_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".ico": "image/x-icon",
    ".woff2": "font/woff2",
}
# blob: only for pictures and videos, to draw a backdrop's still from its file (R-INS-67)
CSP = ("default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data: blob:; "
       "media-src 'self' blob:; font-src 'self'; connect-src 'self'; object-src 'none'; "
       "base-uri 'none'; form-action 'self'; frame-ancestors 'none'")
SAFETY_HEADERS = {
    "Content-Security-Policy": CSP,
    "Cache-Control": "no-store",
    "Pragma": "no-cache",
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Cross-Origin-Opener-Policy": "same-origin",
    "Cross-Origin-Resource-Policy": "same-origin",
}
NO_PAGE = "The setup page's files are missing from the package."
# Said when no browser opened and the page is needed (before the install, and in Settings)
NO_BROWSER_FIX = ("To fix it: install a web browser (for example Microsoft Edge or Google "
                  "Chrome), set it in Windows Settings, Apps, Default apps, then run this again.")


def is_owner_folder(folder):
    """Tell whether `folder` is the owner's program: it has the personal-folder switch file."""
    return os.path.isfile(os.path.join(folder, "config", "personal.json"))


def check_place(host, port, name=""):
    """Refuse any address but this computer's own, and every port the assistant uses.

    0 asks the system for a free port; _bind refuses one it hands out that is taken here.
    """
    if host != guard.LOCAL_HOST:
        raise ValueError("this page listens only on 127.0.0.1")
    if isinstance(port, bool) or not isinstance(port, int) or not 0 <= port <= 65535:
        raise ValueError("the port must be a whole number from 0 to 65535")
    if port in NEVER_PORTS:
        raise ValueError(f"port {port} is one {name or 'the assistant'} or Network Doctor uses")


class _Listener(ThreadingHTTPServer):
    """The HTTP server itself; no other program may share its port."""

    allow_reuse_address = False
    daemon_threads = True

    def server_bind(self):
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):  # Windows: nobody else may bind this port
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()

    def handle_error(self, request, client_address):
        self.owner.log(f"a request failed ({type(sys.exc_info()[1]).__name__})")


class SetupServer:
    """One page session: .port, .one_time_url, .start(), .stop(), .wait(timeout).

    The life of the session (the listener, the link, the idle and goodbye watch) is here; what
    the routes do is public_mode's or owner_mode's, chosen once when the session is made.
    """

    def __init__(self, folder, assistant_name, port, key_checker, store_secret,
                 store_file_secret, find_places, teams_fn, cinemas_fn, log_fn, idle_seconds,
                 settings=False, key_saved=None, plan_dir=None, planned=False,
                 gone_seconds=GONE_SECONDS, plan_root=None, keep_uploads=False,
                 links_saved=None, picture_namer=None, secret_reader=None, for_owner=False,
                 khadijah_folder="", clips_dir="", media_runner=None,
                 save_seconds=SAVE_SECONDS):
        self.folder = os.path.abspath(folder)
        self.for_owner = bool(for_owner)
        self.mode = owner_mode if self.for_owner else public_mode
        self.settings = bool(settings)
        # said when something arrives after the Save; Settings never speaks of a setup (fix 9)
        self.saved_words = ("Your settings are already saved." if self.settings
                            else "The setup is saved.")
        self.saved_again = self.saved_words if self.settings else "The setup is already saved."
        # the owner's pieces (owner_mode): the first assistant's folder (only read), the master
        # clips folder (first setup), a stand-in for FFmpeg's run (tests)
        self.khadijah_folder = os.path.abspath(khadijah_folder) if khadijah_folder else ""
        self.clips_dir = str(clips_dir or "")
        self.media_runner = media_runner
        # R-INS-67: a backdrop's name from the person's own AI (tests give stand-ins); the store
        # reader gives a saved key by name (None: only a typed key is used)
        self.picture_namer = picture_namer or keys.name_picture
        self.key_checker = key_checker or (lambda s, k: keys.check_key(s, k))
        self.store_secret = store_secret
        self.store_file_secret = store_file_secret
        self.key_saved = key_saved  # None: no store is asked (main gives first_run's own)
        self.links_saved = links_saved  # counts the calendar addresses the store holds
        self.log_fn = log_fn
        if self.for_owner:
            self.assistant_name = k2_page.saved_name(self.folder)
            self.secret_reader = k2_save.read_key  # her store: a saved key names a still
            plan_dir, planned, plan_root = None, False, None
        else:
            self.assistant_name = assistant_name or ""
            self.secret_reader = secret_reader
        self.mode.defaults(self, find_places, teams_fn, cinemas_fn)
        self.idle_seconds = float(idle_seconds)
        self.gone_seconds = float(gone_seconds)
        self.save_seconds = float(save_seconds)
        self._saves = 0  # Saves that run or wait their turn (saving())
        self._save_began = None  # when the one that runs got its turn
        self.maybe_stored = False  # a Save that was not whole kept a part, or may have
        self._bye = None  # when the page said goodbye; any later request clears it
        # Audit 2 finding 1: a saved Finish or Settings Save removes this install's plan folder
        # (an abandoned Setup's choices), so a later Setup never starts from choices older than
        # the saved ones. None (tests, the plan page itself, the owner): nothing is removed.
        self.plan_root = plan_root
        # List first (R-INS-49): the plan page reads the install folder and writes only here
        self.plan_dir = os.path.abspath(plan_dir) if plan_dir else None
        # /api/progress: choices.save_progress keeps nothing for None (the owner's page)
        self.progress_folder = None if self.for_owner else (self.plan_dir or self.folder)
        self.planned = bool(planned) and not self.plan_dir  # the second page, after install
        self.plan_saved = False
        self.screens_read = None  # what this computer reported, read at the first catalog
        self.session = guard.Session()
        self.outcome = None
        self._done = threading.Event()
        self._lock = threading.Lock()
        self.save_lock = threading.Lock()  # one save at a time: progress and finish share files
        self.finished = False
        self._closed = False
        self._serving = False
        self._last = time.monotonic()
        self.mode.prepare(self, keep_uploads)
        self._listener = self._bind(port)
        self.port = self._listener.server_address[1]
        self.one_time_url = f"http://{guard.LOCAL_HOST}:{self.port}/start?t={self.session.token}"

    def _bind(self, port):
        for _ in range(5):
            listener = _Listener((guard.LOCAL_HOST, port), Handler)
            if listener.server_address[1] not in NEVER_PORTS:
                listener.owner = self
                return listener
            listener.server_close()  # the system picked a port taken here: pick again
        raise OSError("no free port was found")

    def log(self, line):
        """One plain line for the log: never a key, a pass or a query."""
        if self.log_fn:
            try:
                self.log_fn(line)
            except Exception:  # boundary: a broken log must not stop the page
                pass

    def touch(self):
        """Note a request: the page is in use, and has not said goodbye."""
        self._last = time.monotonic()
        self._bye = None  # a request after a goodbye: the page came back (a reload)

    def page_gone(self):
        """The page's tab said goodbye: the wait ends unless a request follows soon."""
        self._bye = time.monotonic()

    def start(self):
        """Serve in the background and watch for 30 minutes untouched."""
        with self._lock:
            if self._closed or self._serving:
                return
            self._serving = True
        self.touch()
        threading.Thread(target=self._listener.serve_forever, kwargs={"poll_interval": 0.2},
                         name="setup-page", daemon=True).start()
        threading.Thread(target=self._watch_idle, name="setup-page-idle", daemon=True).start()

    def _watch_idle(self):
        step = max(0.05, min(1.0, self.idle_seconds / 4, self.gone_seconds / 4))
        while not self._done.wait(step):
            if self._close("gone", at_rest=True):
                self.log("the page's tab was closed, so it closed")
                return
            if self._close("timed_out", at_rest=True):
                self.log("the page was left alone, so it closed")
                return

    def _is_time(self, outcome):
        """Whether a watched time is up and no Save runs or is answered; the caller holds _lock."""
        now, began = time.monotonic(), self._save_began
        if self.finished:  # the Save's own close follows its answer
            return False
        if self._saves and (began is None or now - began < self.save_seconds):
            return False
        if outcome == "gone":
            return self._bye is not None and now - self._bye >= self.gone_seconds
        return now - self._last >= self.idle_seconds

    @contextlib.contextmanager
    def saving(self):
        """One Save: the page stays open while it waits its turn and runs (R-STP-48)."""
        with self._lock:
            if self._closed:
                raise ConnectionError("the page is closed")
            self._saves += 1
        try:
            with self.save_lock:
                self._save_began = time.monotonic()
                try:
                    yield
                finally:
                    self._save_began = None
        finally:
            with self._lock:  # the times count from here; a goodbye said meanwhile still holds
                self._saves -= 1
                self._last = time.monotonic()
                if self._bye is not None:
                    self._bye = self._last

    def may_have_stored(self):
        """Whether a Save that was not whole kept a part, may have, or still runs."""
        return self.maybe_stored or self.finished or self._saves > 0

    def _close(self, outcome, at_rest=False):
        """Close the page; True when it is closed. `at_rest`: only when that time is up."""
        with self._lock:
            if self._closed:
                return True
            if at_rest and not self._is_time(outcome):
                return False
            self._closed = True
            self.outcome = outcome
            serving = self._serving
        if serving:
            self._listener.shutdown()
        self._listener.server_close()
        self._done.set()
        return True

    def close_soon(self, outcome):
        """Close from another thread, after the reply in hand has been sent."""
        threading.Thread(target=self._close, args=(outcome,), daemon=True).start()

    def stop(self):
        """Close the page from outside: "planned" when the plan page had kept its choices."""
        self._close("planned" if self.plan_saved else "stopped")

    def wait(self, timeout=None):
        """Return "finished", "planned", "timed_out", "gone" or "stopped" once closed, else None."""
        return self.outcome if self._done.wait(timeout) else None

    # ---- what the routes do: the mode's ---------------------------------------------------

    def save_plan(self, picked):
        """Keep the plan page's choices (public mode); ValueError when none can be kept."""
        return self.mode.save_plan(self, picked)

    def progress(self):
        """The saved progress the catalog hands the page, or None."""
        return self.mode.progress(self)

    def catalog(self, city):
        """The catalog the page draws from: the public one, plus "k2" in the owner's mode."""
        return self.mode.catalog(self, city)

    def backdrop(self, place, name, length, read, light=""):
        """Stream one picked photo or video to disk; (status, reply)."""
        return self.mode.backdrop(self, place, name, length, read, light=light)

    def photo(self, name, length, read):
        """Keep the assistant's photo until Finish (public mode); (status, reply)."""
        return self.mode.photo(self, name, length, read)

    def places(self, text):
        """Places that match what was typed."""
        return self.mode.places_for(self, text)

    def teams(self, league_key):
        """A built-in league's teams, with no key and no request."""
        return self.mode.teams(self, league_key)

    def sports_teams(self, league_key, typed, again):
        """One league's teams, read with the key."""
        return self.mode.sports_teams(self, league_key, typed, again)

    def cinemas(self, lat, lon):
        """The cinemas near a position."""
        return self.mode.cinemas(self, lat, lon)

    def finish(self, body):
        """Save the page's choices and keys; the reply never holds a key."""
        return self.mode.finish(self, body)

    def forget_plan(self):
        """Remove this install's plan folder (choices only, never a key or a file sent)."""
        public_mode.forget_plan(self)

    # ---- what both modes do ---------------------------------------------------------------

    def check_key(self, body):
        """Check a typed AI key with its maker; {"result", "words"}, never a crash."""
        service, key = body.get("service"), body.get("key")
        try:
            result = self.key_checker(service, key)
        except Exception:  # boundary: a broken check is a key not checked, never a crash
            result = {"result": "not_checked", "words": "The key could not be checked now."}
        return {"result": str(result.get("result", "not_checked")),
                "words": str(result.get("words", ""))}

    def picture_name(self, body):
        """Ask the person's own AI to name one still; {"ok": True, "name": "" or a name}."""
        none = {"ok": True, "name": ""}
        service, typed, image = body.get("service"), body.get("key"), body.get("image")
        if service not in keys.KEY_NAMES or not isinstance(image, str):
            return none
        if len(image) > PICTURE_B64_MAX:
            return none
        try:
            still = base64.b64decode(image, validate=True)
        except (ValueError, TypeError):
            return none
        if not still.startswith(b"\xff\xd8\xff"):  # a JPEG, as the page makes it
            return none
        key = typed.strip() if isinstance(typed, str) and typed.strip() else None
        if key is None and self.secret_reader:
            try:
                key = self.secret_reader(keys.KEY_NAMES[service]) or None
            except Exception:  # boundary: a store that cannot be read: no saved key
                key = None
        if not key:
            return none
        try:
            said = self.picture_namer(service, key, still)
        except Exception:  # boundary: an AI that fails gives no name; the key is never said
            said = ""
        return {"ok": True, "name": keys.clean_name(said)}


def _json_body(handler, limit=BODY_MAX):
    """The request body as a JSON object, or (status, words) when it cannot be one."""
    if handler.headers.get_content_type() != "application/json":
        return None, (415, "Only JSON is taken.")
    try:
        length = int(handler.headers.get("Content-Length") or "")
    except ValueError:
        return None, (411, "The length is missing.")
    if length < 0 or length > limit:
        return None, (413, "That is too much to send.")
    try:
        body = json.loads(handler.rfile.read(length).decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        return None, (400, "That could not be read.")
    if not isinstance(body, dict):
        return None, (400, "That could not be read.")
    return body, None


class Handler(BaseHTTPRequestHandler):
    """One request: the guard first, then the route."""

    server_version = "SetupPage"
    sys_version = ""
    timeout = 30  # seconds a connection may stay silent

    @property
    def owner(self):
        """The running session (SetupServer) this listener belongs to."""
        return self.server.owner

    # ---- replies, each with the safety headers --------------------------------------------

    def end_headers(self):
        for name, value in SAFETY_HEADERS.items():
            self.send_header(name, value)
        super().end_headers()

    def _send(self, status, body, ctype, extra=None):
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        for name, value in (extra or {}).items():
            self.send_header(name, value)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)
        self.wfile.flush()

    def reply(self, status, data):
        self._send(status, public_mode.as_json(data).encode("utf-8"),
                   "application/json; charset=utf-8")

    def _plain(self, status, words):
        self._send(status, (words + "\n").encode("utf-8"), "text/plain; charset=utf-8")

    def _file(self, rel):
        rel = urllib.parse.unquote(rel)
        parts = rel.replace("\\", "/").split("/")
        if not rel or any(p in ("", ".", "..") for p in parts) or ":" in rel:
            return self._plain(404, "Not found.")
        root = os.path.realpath(STATIC_DIR)
        path = os.path.realpath(os.path.join(root, *parts))
        ctype = FILE_TYPES.get(os.path.splitext(path)[1].lower())
        if not path.startswith(root + os.sep) or not ctype or not os.path.isfile(path):
            if rel == "index.html":
                return self._plain(503, NO_PAGE)
            return self._plain(404, "Not found.")
        with open(path, "rb") as f:
            self._send(200, f.read(), ctype)

    # ---- the log never holds the pass, a query or a key ----------------------------------

    def log_request(self, code="-", size="-"):
        path = urllib.parse.urlsplit(self.path).path if isinstance(self.path, str) else ""
        self.owner.log(f"{self.command} {path[:80]} {code}")

    def log_error(self, format, *args):
        self.owner.log("a request could not be read")

    def log_message(self, format, *args):
        self.owner.log("a request was answered")

    # ---- the routes -----------------------------------------------------------------------

    def do_GET(self):
        self._route("GET")

    def do_POST(self):
        self._route("POST")

    def _route(self, method):
        try:
            self._guarded(method)
        except (BrokenPipeError, ConnectionError):
            pass
        except Exception as problem:  # boundary: one bad request never stops the page
            self.owner.log(f"a request failed ({type(problem).__name__})")
            try:
                self._plain(500, "Something went wrong. Try again.")
            except OSError:
                pass

    def _guarded(self, method):
        owner = self.owner
        owner.touch()
        if not guard.is_local_caller(self.client_address[0]):
            return self._plain(403, "Only this computer may open the setup page.")
        if not guard.host_ok(self.headers.get("Host"), owner.port):
            return self._plain(403, "Open the setup page by the link Setup gave.")
        url = urllib.parse.urlsplit(self.path)
        query = urllib.parse.parse_qs(url.query)
        if method == "GET" and url.path == "/start":
            cookie = owner.session.redeem((query.get("t") or [""])[0])
            if not cookie:
                return self._plain(403, "This link has already been used. "
                                        "Open Settings again to get a new one.")
            set_cookie = (f"{guard.COOKIE_NAME}={cookie}; HttpOnly; SameSite=Strict; Path=/")
            return self._send(303, b"", "text/plain; charset=utf-8",
                              {"Location": "/", "Set-Cookie": set_cookie})
        if not owner.session.cookie_ok(self.headers.get("Cookie")):
            return self._refused(method, 403, "Open the setup page by the link Setup gave.")
        if method == "GET":
            return self._get(url.path, query)
        if not guard.origin_ok(self.headers.get("Origin"), owner.port):
            return self._refused(method, 403, "Only the setup page itself may send this.")
        site = self.headers.get("Sec-Fetch-Site")
        if site and site != "same-origin":
            return self._refused(method, 403, "Only the setup page itself may send this.")
        if url.path == "/api/backdrop":  # a file's own bytes, never JSON, streamed to disk
            return self._backdrop(query)
        if url.path == "/api/assistant-photo":  # R-INS-68: the photo's own bytes, never JSON
            return self._photo(query)
        # only Finish may carry a voice recording; every other route keeps the small limit
        limit = FINISH_BODY_MAX if url.path == "/api/finish" else BODY_MAX
        body, refused = _json_body(self, limit)
        if refused:
            return self._plain(*refused)
        return self._post(url.path, body)

    def _sent_length(self):
        """Return the request's Content-Length as a number, or None when it is missing."""
        try:
            return int(self.headers.get("Content-Length") or "")
        except ValueError:
            return None

    def _drain(self, length):
        """Read and drop a refused upload's bytes, so the page gets the answer (installer list).

        Answering while the file is still arriving and then closing made the page lose the
        answer now and then. Past DRAIN_MAX the connection is closed after the answer instead.
        """
        if not length or length <= 0:
            return
        if length > DRAIN_MAX:
            self.close_connection = True
            return
        left = length
        while left > 0:
            chunk = self.rfile.read(min(65536, left))
            if not chunk:
                break
            left -= len(chunk)

    def _refused(self, method, status, words):
        """Refuse a request from this computer, reading a POST's bytes first (as uploads)."""
        if method == "POST":
            self._drain(self._sent_length())
        return self._plain(status, words)

    def _upload_refused(self, status, reply, length):
        """Answer a refused upload once its bytes are read (or the connection is to close)."""
        self._drain(length)
        if isinstance(reply, str):
            return self._plain(status, reply)
        return self.reply(status, reply)

    def _counted_read(self):
        """Return (read, count): rfile.read, with count() telling how many bytes it gave."""
        given = [0]

        def read(size):
            chunk = self.rfile.read(size)
            given[0] += len(chunk)
            return chunk

        return read, lambda: given[0]

    def _backdrop(self, query):
        length = self._sent_length()
        if self.headers.get_content_type() != "application/octet-stream":
            return self._upload_refused(415, "Only a file's own bytes are taken here.", length)
        if length is None:
            self.close_connection = True
            return self._plain(411, "The length is missing.")
        if length <= 0 or length > BACKDROP_MAX:
            return self._upload_refused(413, "That file is too large (4 GB at most).", length)
        if self.owner.finished:
            return self._upload_refused(409, {"ok": False, "problem": self.owner.saved_words},
                                        length)
        read, count = self._counted_read()
        status, reply = self.owner.backdrop((query.get("place") or [""])[0],
                                            (query.get("name") or [""])[0], length, read,
                                            light=(query.get("light") or [""])[0])
        if status != 200:  # refused before all its bytes were read
            return self._upload_refused(status, reply, length - count())
        return self.reply(status, reply)

    def _photo(self, query):
        length = self._sent_length()
        if self.headers.get_content_type() != "application/octet-stream":
            return self._upload_refused(415, "Only a file's own bytes are taken here.", length)
        if length is None:
            self.close_connection = True
            return self._plain(411, "The length is missing.")
        if length <= 0 or length > PHOTO_MAX:
            return self._upload_refused(413, "That photo is too large (15 MB at most).", length)
        if self.owner.finished:
            return self._upload_refused(409, {"ok": False, "problem": self.owner.saved_words},
                                        length)
        read, count = self._counted_read()
        status, reply = self.owner.photo((query.get("name") or [""])[0], length, read)
        if status != 200:  # refused before all its bytes were read
            return self._upload_refused(status, reply, length - count())
        return self.reply(status, reply)

    def _get(self, path, query):
        owner = self.owner

        def one(name):
            return (query.get(name) or [None])[0]

        if path in ("/", "/index.html"):
            return self._file("index.html")
        if path.startswith("/static/"):
            return self._file(path[len("/static/"):])
        if path == "/api/catalog":
            return self.reply(200, owner.catalog(one("city") or ""))
        if path == "/api/places":
            return self.reply(200, owner.places(one("q")))
        if path == "/api/teams":
            return self.reply(200, owner.teams(one("league")))
        if path == "/api/cinemas":
            return self.reply(200, owner.cinemas(one("lat"), one("lon")))
        return self._plain(404, "Not found.")

    def _post(self, path, body):
        owner = self.owner
        if path == "/api/check-key":
            return self.reply(200, owner.check_key(body))
        if path == "/api/picture-name":  # R-INS-67: after the install only, never after a save
            if owner.plan_dir or owner.finished:
                return self.reply(409, {"ok": False, "name": ""})
            reply = owner.picture_name(body)
            body.clear()  # a typed key is dropped at once
            return self.reply(200, reply)
        if path == "/api/sports-teams":  # R-VLC-14: the key only in this body, after install
            names = set(body)
            league, typed, again = body.get("league"), body.get("key", ""), body.get("again")
            body.clear()  # a typed key is dropped at once
            if (not names <= SPORTS_BODY or not isinstance(league, str)
                    or not isinstance(typed, str) or not isinstance(again, (bool, type(None)))):
                return self.reply(400, {"ok": False, "problem": "That could not be read."})
            if owner.plan_dir or owner.finished:
                return self.reply(409, first_run.teams_answer(league, why="not-installed"))
            return self.reply(200, owner.sports_teams(league, typed, bool(again)))
        if path == "/api/bye":  # the tab is being unloaded; a reload comes back at once
            owner.page_gone()
            return self.reply(200, {"ok": True})
        if path == "/api/progress":
            if set(body) != {"choices"}:
                return self.reply(400, {"ok": False, "problem": "Only the choices are kept."})
            with owner.save_lock:
                if owner.finished:
                    return self.reply(409, {"ok": False, "problem": owner.saved_words})
                try:
                    choices.save_progress(owner.progress_folder, body["choices"])
                except ValueError:
                    return self.reply(400, {"ok": False, "problem": "Keys are never kept in "
                                                                    "the saved progress."})
            return self.reply(200, {"ok": True})
        if path == "/api/plan-done":  # Install on "Have these ready": the plan page's end
            if not owner.plan_dir or set(body) != {"choices"}:
                return self.reply(400, {"ok": False, "problem": "Only the choices are kept."})
            with owner.save_lock:
                if owner.finished:
                    return self.reply(409, {"ok": False, "problem": "Your choices are kept."})
                try:
                    owner.save_plan(body["choices"])
                except ValueError:
                    return self.reply(400, {"ok": False, "problem": "Keys are never kept in "
                                                                    "the saved progress."})
                owner.finished = True
            try:
                self.reply(200, {"ok": True})
            finally:  # also when the tab is gone and takes no answer
                owner.log("the choices were kept for the install")
                owner.close_soon("planned")
            return None
        if path == "/api/finish":
            with owner.saving():
                if owner.finished:
                    body.clear()
                    return self.reply(409, {"ok": False, "saved": [], "missing": [],
                                            "problems": [owner.saved_again],
                                            "notes": []})
                before, owner.maybe_stored = owner.maybe_stored, True  # until it is known
                reply = owner.finish(body)
                body.clear()  # the keys are dropped as soon as they are stored
                owner.finished = bool(reply["ok"])
                owner.maybe_stored = not reply["ok"] and bool(before or any(reply.get(
                    part) for part in ("saved", "settings_saved", "files_saved", "key_lost")))
            try:
                self.reply(200, reply)
            finally:  # also when the tab is gone and takes no answer
                if reply["ok"]:
                    owner.log("the setup was saved")
                    owner.close_soon("finished")
            return None
        return self._plain(404, "Not found.")


def make_server(folder, *, assistant_name=None, host="127.0.0.1", port=0, key_checker=None,
                store_secret=None, find_places=None, log_fn=None, idle_seconds=IDLE_SECONDS,
                store_file_secret=None, teams_fn=None, cinemas_fn=None, settings=False,
                key_saved=None, plan_dir=None, planned=False, gone_seconds=GONE_SECONDS,
                plan_root=None, keep_uploads=False, links_saved=None, picture_namer=None,
                secret_reader=None, owner=None, khadijah_folder="", clips_dir="",
                media_runner=None, save_seconds=SAVE_SECONDS):
    """Make (not start) the page server; raises ValueError for any address but this computer.

    `owner`: True runs the owner's own Settings (owner_mode); False the public page; None (the
    default) chooses by the folder: the owner's program has config\\personal.json. This is the one
    place the mode is chosen. For the owner, `khadijah_folder` is the first assistant's folder
    (only read), `clips_dir` the master folder of the final clips (read; first setup only) and
    `media_runner` stands in for subprocess.run in a picked file's loop step (given one, FFmpeg
    is not looked up).
    For the public page: `settings` is the installed copy's Settings (R-INS-46); `key_saved(name)`
    tells whether this copy's store holds a key (main gives the install folder's own store;
    tests give a stand-in; None asks no store); `plan_dir` is the plan page before install and
    `planned` the page after it (R-INS-49); `plan_root` is where install.ps1 keeps plans, and a
    saved Finish removes this install's one (R-INS-53); `keep_uploads`: the page opened once more
    after a closed one keeps the files sent to it; `links_saved()` counts the calendar addresses
    this copy's store holds; `picture_namer(service, key, still)` names a backdrop's still
    (default keys.name_picture); `secret_reader(name)` gives a key this copy's store holds.
    """
    folder = os.path.abspath(str(folder))
    for_owner = is_owner_folder(folder) if owner is None else bool(owner)
    named = k2_page.saved_name(folder) if for_owner else (assistant_name or "")
    check_place(host, port, named)
    return SetupServer(folder, assistant_name, port, key_checker, store_secret,
                       store_file_secret, find_places, teams_fn, cinemas_fn, log_fn,
                       idle_seconds, settings=settings, key_saved=key_saved,
                       plan_dir=plan_dir, planned=planned, gone_seconds=gone_seconds,
                       plan_root=plan_root, keep_uploads=keep_uploads, links_saved=links_saved,
                       picture_namer=picture_namer, secret_reader=secret_reader,
                       for_owner=for_owner, khadijah_folder=khadijah_folder,
                       clips_dir=clips_dir, media_runner=media_runner, save_seconds=save_seconds)


def _saved_name(folder):
    """The assistant's name already saved in this install, for a rerun with none given."""
    try:
        with open(personal_path.settings_path(folder), encoding="utf-8-sig") as f:
            name = json.load(f).get("assistant_name")
    except (OSError, ValueError, AttributeError, personal_path.PersonalError):
        return ""
    return name.strip() if isinstance(name, str) else ""


def _wait_for(server):
    """Wait for the page to close; Ctrl+C stops it. Returns the outcome."""
    try:
        outcome = None
        while outcome is None:
            outcome = server.wait(1)
    except KeyboardInterrupt:
        server.stop()
        outcome = "stopped"
    return outcome


def not_whole(server, outcome):
    """Settings closed without a whole Save, but one may have kept something: say so.

    Returns PART (the launcher restarts the assistant), UNSURE after Ctrl+C, or None.
    """
    if not server.may_have_stored():
        return None
    print("The Settings page was closed after a Save that was not whole: some of what you chose "
          "may be saved. Open Settings again to see what is stored.")
    return UNSURE if outcome == "stopped" else PART


def _run_owner(args, folder, opener):
    """The owner's Settings (or first setup): open the page and wait; 0 when saved, else 3.

    It runs in this process: the installer copy handed this case to open-settings.ps1, which
    starts this same server, so that would loop in one copy.
    """
    clips = "" if args.settings else args.clips
    named = k2_page.saved_name(folder)
    title = f"{named} Settings" if named else "Settings"  # her saved name, plain when none
    try:
        server = make_server(folder, owner=True,
                             khadijah_folder=(os.path.abspath(args.khadijah_folder)
                                              if args.khadijah_folder else ""),
                             clips_dir=clips, settings=args.settings, port=args.port)
        server.start()
    except (OSError, ValueError) as problem:
        print(f"{title} could not start ({problem}), so nothing was changed.")
        return FALLBACK
    try:
        opened = bool(opener(server.one_time_url))
    except Exception:  # boundary: no browser at all
        opened = False
    if not opened:
        server.stop()
        print("No browser opened, so nothing was changed. " + NO_BROWSER_FIX)
        return FALLBACK
    print(f"{title} is open in your browser. Save it there; this window waits.")
    print("If no page opened, paste this link into your browser (it works once):")
    print(server.one_time_url)
    outcome = _wait_for(server)
    if outcome == "finished":
        return 0  # the launcher says it is saved (screenshot fix 8: said once)
    part = not_whole(server, outcome)
    if part:
        return part
    print("The Settings page was closed without a Save, so nothing was changed.")
    return FALLBACK


def _run_public(args, folder, opener):
    """The public page: first-time setup, the plan page, the page after install, or Settings.

    The plan page (--plan-dir) returns CLOSED (4) or IDLE (5) instead of FALLBACK when it is
    closed or left alone before Install.
    """
    name = " ".join(args.assistant_name.split()) or _saved_name(folder)
    plan = args.plan_dir or None
    # Settings has no typed questions behind it: a page that does not open changes nothing;
    # before install, nothing is installed
    then = ("so nothing was changed" if args.settings
            else "so nothing was installed" if plan
            else "so the questions are asked here instead")
    # the plan page runs from a copy outside the install folder: the install's own store
    saved = first_run.secret_saved_for(folder) if plan else first_run.secret_saved
    links = first_run.calendar_links_counter(first_run.service_name(folder) if plan else None)
    # after the install and in Settings, a saved Finish removes the plan an earlier Setup left
    plan_root = None if plan else public_mode.plan_root()
    # Audit 2 finding 2: the page after the install that is closed or left alone opens once more
    # (its choices are in the install's saved progress, and the files sent to it are kept)
    # before the typed questions. Never before the install or in Settings.
    tries = 1 if (plan or args.settings) else 2
    for attempt in range(tries):
        again = attempt > 0
        try:
            server = make_server(folder, owner=False, assistant_name=name, settings=args.settings,
                                 key_saved=saved, plan_dir=plan, planned=args.planned,
                                 plan_root=plan_root, keep_uploads=again, links_saved=links,
                                 secret_reader=(None if plan
                                                else first_run.secret_reader_for(folder)),
                                 port=args.port)
            server.start()
        except (OSError, ValueError) as problem:
            print(f"The setup page could not start ({type(problem).__name__}), {then}.")
            return FALLBACK
        try:
            opened = bool(opener(server.one_time_url))
        except Exception:  # boundary: no browser at all
            opened = False
        if not opened:
            server.stop()
            print("No browser opened, " + ("so nothing was changed." if args.settings
                                            else "so nothing was installed." if plan
                                            else "so the setup questions are asked here instead."))
            if plan or args.settings:  # the page is needed: say how to get a browser to open
                print(NO_BROWSER_FIX)
            return FALLBACK
        if plan:
            print("The setup page is open in your browser. Choose what you want there and read "
                  "what to have ready. Nothing is installed until you press Install on it; "
                  "closing this window stops Setup with nothing installed.")
        else:
            print("The setup page is open in your browser. Finish it there; this window waits.")
        print("If no page opened, paste this link into your browser (it works once):")
        print(server.one_time_url)
        outcome = _wait_for(server)
        if outcome == "finished":
            if not args.settings:  # Settings' own window says it (open-settings.ps1): once
                print("The setup is saved.")
            return 0
        if plan:
            if outcome == "planned":
                print("Your choices are kept. Setup now installs the app.")
                return 0
            if outcome == "timed_out":
                print("The setup page was left alone for 30 minutes, so it closed by itself. "
                      "Nothing was installed; the choices you made are kept.")
                return IDLE
            print("The setup page was closed before Install, so nothing was installed.")
            return CLOSED
        part = not_whole(server, outcome) if args.settings else None
        if part:
            return part
        if outcome not in ("gone", "timed_out") or attempt + 1 >= tries:
            break
        print("The setup page was " + ("closed" if outcome == "gone" else "left alone for 30 "
              "minutes") + " before Finish. It opens once more, with your choices and the "
              "files you sent; if it is closed again, the questions are asked here instead.")
    print(f"The setup page was closed before Finish, {then}.")
    return FALLBACK


def main(argv=None, open_browser=None):
    """Open the page and wait; return 0 when saved, FALLBACK (3) when not (4 and 5: plan page)."""
    parser = argparse.ArgumentParser(description="The assistant's setup page in the browser.")
    parser.add_argument("--folder", default=K2_DIR, help="the program's or install folder")
    parser.add_argument("--assistant-name", default="", help="the name Setup already asked")
    parser.add_argument("--khadijah-folder", default=KHADIJAH_DIR,
                        help="the first assistant's folder (only read; owner's page); none by "
                             "default, so none is read")
    parser.add_argument("--settings", action="store_true",
                        help="Settings, from the SETTINGS button: start from what is saved")
    parser.add_argument("--clips", default=k2_page.master_clips(),
                        help="the master folder of the final clips (owner's page; first setup "
                             "only)")
    parser.add_argument("--plan-dir", default="",
                        help="before install: keep the choices here, write nothing in --folder")
    parser.add_argument("--planned", action="store_true",
                        help="after install: open at Connect with the plan's choices")
    parser.add_argument("--no-launcher", action="store_true",
                        help="accepted and ignored: the owner's Settings runs in this process")
    parser.add_argument("--port", type=int, default=0, help="0: a free port the system picks")
    parser.add_argument("--name", action="store_true",
                        help="only print the saved assistant name (JSON text, \"\" when none) for "
                             "the launcher's own lines, and open nothing")
    args = parser.parse_args(argv)
    folder = os.path.abspath(args.folder)
    if args.name:  # screenshot fix 2: the launcher names the assistant by its saved name
        print(json.dumps(k2_page.saved_name(folder)))
        return 0
    opener = open_browser or webbrowser.open
    if is_owner_folder(folder):
        return _run_owner(args, folder, opener)
    return _run_public(args, folder, opener)


if __name__ == "__main__":
    sys.exit(main())
