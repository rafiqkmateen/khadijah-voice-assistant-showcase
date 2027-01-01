"""The one place the debug Chrome is defined (review finding 24).

Its port, profile, Chrome paths and launch flags; when it is closed for being idle; and the switch
to a window on the person's screen and back.

Used by the server and by the readers that run as their own programs. Loading it needs the
standard library and util.run_mode only: services/hidden_desktop.py and services/processes.py are
loaded inside the functions that need them.

Rules:
- Chrome is started detached, so it outlives whoever started it.
- Every read that needs Chrome holds in_use() from before ensure_running() until the read is over,
  a child process included. While anything holds it, Chrome is never closed.
- After IDLE_CLOSE_SECONDS with nothing holding in_use(), idle_close_loop() closes Chrome
  gracefully (the DevTools Browser.close command). The next read starts it again through
  ensure_running().
- That command goes to HOST. A program there that is not the Chrome of find_chrome() is never sent
  it. Nor is another tool's Chrome, run from the same chrome.exe: whose() knows it by its profile
  folder.
- While another program holds HOST, our Chrome listens on [::1], where that command does not reach
  it. There, and nowhere else in this file, its process is ended: _end_elsewhere(). A read,
  a start-up and a failed start leave it alone while it shows on his screen: _shown_elsewhere().
- While another program holds HOST, for certain, no read goes on, with the mark or without: it
  hears that, see taken(), and the health look says it too. A start that finds it so is no success.
- The STOP button (services/killswitch.py) kills what listens on the port, at every address,
  except what whose() knows for certain to be another tool's Chrome.
- Two callers that start it at the same moment are harmless: a second Chrome on the same profile
  hands off to the first one and exits.
- Every read uses the browser on its hidden desktop. A window on his screen that he opened himself
  is his: no read uses it without the mark, and none closes it.
- open_on_screen() closes it and starts it as a window on the person's screen; until
  close_on_screen() only reads with the mark (on_screen_read()) may use it.
- show() and close() are for the person's own script, a program of its own.
"""

import asyncio
import base64
import contextlib
import contextvars
import http.client
import json
import logging
import os
import socket
import subprocess
import threading
import time

from util import run_mode

HOST = "127.0.0.1"
# This app's own port. The earlier app's hidden browser keeps 9222: neither can close the other's.
PORT = run_mode.helper_port(9322)
CDP_URL = f"http://{HOST}:{PORT}"
WAIT_SECONDS = 15  # how long to wait for the port after starting Chrome
IDLE_CLOSE_SECONDS = 300  # Chrome is closed once no read has used it for this long
IDLE_CHECK_SECONDS = 30  # how often idle_close_loop() looks
CLOSE_WAIT_SECONDS = 10  # how long a graceful close may take before the port is gone
# after the port is gone, time for the old process to exit before a read may start a new one
CLOSE_SETTLE_SECONDS = 2
# how long a read waits for a close, or a switch, that is under way
CLOSING_LIMIT_SECONDS = CLOSE_WAIT_SECONDS + CLOSE_SETTLE_SECONDS + 5
SWITCH_WAIT_SECONDS = 190  # how long open_on_screen() waits for the reads under way to end
# The debug Chrome's own profile (its sign-ins), inside this project's folder:
# <project>\.cache\chrome-profile. Created on the first launch; kept out of Git. It is never the
# earlier app's profile and never your own Chrome's.
PROFILE = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".cache", "chrome-profile"
)
WINDOW_WAIT_SECONDS = 2  # how long where() looks: a Chrome that has just started has no window yet
START_LOOK_SECONDS = 10  # how long a start is given to draw its first window
# Where the window goes: the only copy of these numbers.
PARKED_PLACE = {"left": -32000, "top": -32000, "width": 1280, "height": 800}  # off every monitor
SHOWN_PLACE = {"left": 80, "top": 60, "width": 1200, "height": 820}


def _window_flags(place):
    """Return Chrome's two flags for a place: its position, its size."""
    return ["--window-position={left},{top}".format(**place),
            "--window-size={width},{height}".format(**place)]


# The size only: nothing on its desktop is on screen. The pages' width depends on the size, so
# hidden keeps the one that the version before parked its window with.
HIDDEN_WINDOW = _window_flags(PARKED_PLACE)[1:]
# The position is given outright, because Chrome may remember the parked one.
SHOWN_WINDOW = _window_flags(SHOWN_PLACE)
SHOWN_ENV = "ASSISTANT_BROWSER_SHOWN"  # "1" in a child program's environment is the mark too
ON_HIS_SCREEN = "in use on your screen"  # ensure_running()'s answer to a read without the mark
TAKEN = "another program has its place"  # its answer when taken() says so
# What the person is told when the window on the screen is open for another read, and when the
# window of this very read has gone; see why_not().
ANOTHER_READS = ("The browser is open on your screen for another read. Do what its page asks; "
                 "that window closes by itself. Then ask again.")
WINDOW_GONE = "The window on your screen was closed before the page was read. Ask again."
# What the person is told for any other answer without a browser; see why_not().
NO_BROWSER = {
    ON_HIS_SCREEN: "The browser is open on your screen. Close that window, then ask again.",
    "no-chrome": "I can't find Chrome.",
    "failed": "I couldn't start the hidden browser.",
    TAKEN: f"Another program has taken the place of my hidden browser (port {PORT}). "
           "Close that program, then ask again. If you see no such program, restart the laptop.",
}
CHROME_PATHS = [  # the first one that exists is used
    os.path.join(folder, "Google", "Chrome", "Application", "chrome.exe")
    for folder in (
        os.environ.get("ProgramFiles", r"C:\Program Files"),
        os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"),
        os.environ.get("LOCALAPPDATA", os.path.join(os.path.expanduser("~"), "AppData", "Local")),
    )
]

OURS, ANOTHERS = "ours", "another tool's"  # whose()'s two certain answers

log = logging.getLogger("assistant.chrome")

# Who is using Chrome, in this server process. _lock guards _users, _last_used, _shown_for,
# _ending and _taken_by, and is never held while waiting or while asking Windows. _not_closing is
# clear only while a close or a switch is under way, and ensure_running() waits for it, so a read
# never attaches to a Chrome that is shutting down.
_lock = threading.Lock()
_users = 0
_last_used = time.monotonic()
_not_closing = threading.Event()
_not_closing.set()
# One hidden start or switch at a time. _shown_for, how many reads the window on his screen is
# open for, changes only while this is held.
_switch_lock = threading.Lock()
_shown_for = 0
# The Chrome that was last asked to close, or last seen on his screen (he may close that one
# himself), while it may still run: its process ids and its program file. Always replaced whole.
# See _wait_for_the_old().
_NOBODY = (frozenset(), None)
_ending = _NOBODY
_taken_by = frozenset()  # the processes that taken() last named in the log
# What the idle close saw at its last look, (process ids, on his screen), and since when it counts
# as left alone. Only close_if_idle() uses these two.
_seen = (frozenset(), False)
_seen_since = 0.0
_marked = contextvars.ContextVar("chrome_on_screen_read", default=False)

# what a close can fail with; see _send_browser_close()
_CLOSE_ERRORS = (OSError, http.client.HTTPException, ValueError, KeyError, IndexError)


def port_open(timeout=1.0):
    """True when something accepts connections on the debug port."""
    try:
        with socket.create_connection((HOST, PORT), timeout=timeout):
            return True
    except OSError:
        return False


def find_chrome():
    """Path of the first Chrome install found, or None."""
    return next((p for p in CHROME_PATHS if os.path.isfile(p)), None)


def _own(at_host=False):
    """Return _own_pids(), and the program file they were found by (None without a Chrome).

    With `at_host` only those that listen at HOST, where a close is sent.
    """
    from services import processes

    exe = find_chrome()
    if not exe:
        return set(), None
    pids = processes.listeners_for(HOST, PORT)[0] if at_host else processes.listening_pids(PORT)
    return processes.running(pids, exe), exe


def _own_pids():
    """Return the processes listening on the port whose program is the Chrome of find_chrome()."""
    return _own()[0]


def _on_another_drive(folder):
    """Return whether full path `folder` is on another drive or network share than PROFILE.

    Told from the text alone: nothing is asked of the disk. Windows' two marks in front of a
    drive letter do not count.
    """
    here, there = (
        os.path.splitdrive(os.path.normcase(path))[0]
        .removeprefix("\\\\?\\").removeprefix("\\\\.\\")
        for path in (PROFILE, folder))
    return here != there


def whose(pid):
    """Return whose Chrome process `pid` is: OURS, ANOTHERS, or None when that cannot be told.

    The one judgement for every close here, taken() and STOP; each decides what None means. The
    profile folder on its command line tells: PROFILE is ours; another folder, or none, is another
    tool's. One that is not a full path is another's, and is never looked for under our own. None:
    the line cannot be read, the process has ended, or it is not the Chrome of find_chrome().
    A folder on another drive or network share than PROFILE is another's and is not looked up: an
    address that never answers takes Windows 21 seconds, and STOP waits. One that cannot be looked
    up raises nothing: STOP has more to end after this one.
    """
    from services import processes

    # the folder first: without psutil there is none, and PowerShell is not asked for the program
    folder, exe = processes.profile_folder(pid), find_chrome()
    if folder is None or not exe or not processes.running({pid}, exe):
        return None
    try:
        ours = os.path.isabs(folder) and not _on_another_drive(folder) and (
            os.path.normcase(folder) == os.path.normcase(PROFILE)
            or os.path.normcase(os.path.realpath(folder))
            == os.path.normcase(os.path.realpath(PROFILE)))
    except OSError:  # Windows cannot look it up, so it is not PROFILE
        ours = False
    return OURS if ours else ANOTHERS


def _elsewhere():
    """Return the processes of our Chrome, for certain, on the port but not at HOST."""
    from services import processes

    return {pid for pid in processes.listeners_for(HOST, PORT)[1] if whose(pid) == OURS}


def taken():
    """Return whether another program holds HOST, for certain; the log says once what it is.

    Everyone there must be another tool's Chrome, or a program that is not Chrome: one that cannot
    be told is a no. One that listens on every address counts only when nobody is at HOST itself.
    Never called while holding _lock: it asks Windows.
    """
    global _taken_by
    from services import processes

    exe = find_chrome()
    # no psutil: none can be judged. A look at a shut port takes all its time, at every cold start
    if not exe or processes.psutil is None or not port_open(0.5):
        return False
    at_host, others = processes.listeners_for(HOST, PORT)
    found = {pid: whose(pid) for pid in at_host or others}
    if not at_host:  # ours is at [::1] then: it is not what answers at HOST
        found = {pid: judged for pid, judged in found.items() if judged != OURS}
    # the folder first, as in whose(): one that has ended or cannot be read has none
    if not found or any(judged == OURS or judged is None and (
            processes.profile_folder(pid) is None or processes.running({pid}, exe))
            for pid, judged in found.items()):
        return False
    with _lock:
        known, _taken_by = _taken_by, frozenset(found)
    if known != found.keys():
        log.warning("Another program has the place of the hidden browser: %s",
                    "another tool's Chrome" if ANOTHERS in found.values()
                    else "a program that is not Chrome")
    return True


def desktop_name():
    """Name of the hidden desktop, made from the port: two copies of the app never share one."""
    return f"assistant-browser-{PORT}"


def launch(visible=False):
    """Start the debug Chrome detached; True when the process was started.

    The port may still be opening. It starts on a separate Windows desktop that is never on
    screen, or with `visible` as an ordinary window on the screen. Neither lets a site ask for a
    permission. Call it only when where() is 'off' and ours at any other address has been ended,
    see _end_elsewhere(): a Chrome already running on this profile may take over the start, on its
    own desktop. A start that fails is False; another way is never tried instead.

    Hidden is refused, before anything starts, when the app runs as administrator: Chrome would
    start itself again as an ordinary program, and its window could come up on the screen. That
    this is what Chrome does there has not been proven by a run.
    """
    exe = find_chrome()
    if not exe:
        return False
    if not visible:
        from services import hidden_desktop

        if hidden_desktop.is_administrator():
            log.warning("The browser was not started hidden: the app runs as administrator, and "
                        "its window could then come up on the screen")
            return False
    command = [
        exe,
        f"--remote-debugging-port={PORT}",
        f"--remote-debugging-address={HOST}",
        f"--user-data-dir={PROFILE}",
        *(SHOWN_WINDOW if visible else HIDDEN_WINDOW),
        "--disable-session-crashed-bubble",
        "--hide-crash-restore-bubble",
        "--no-first-run",
        "--no-default-browser-check",
        "--deny-permission-prompts",
    ]
    try:
        os.makedirs(PROFILE, exist_ok=True)
        if not visible:
            hidden_desktop.start(desktop_name(), command)
        else:
            subprocess.Popen(
                command,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=getattr(subprocess, "DETACHED_PROCESS", 0)
                | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0),
            )
        return True
    except OSError:
        return False


def _on_his_desktop(pids):
    """Return 'shown', 'parked' or '' (no window) for processes `pids` on the person's desktop.

    One look, no waiting. OSError when Windows cannot be read; without processes it is not asked.
    """
    from services import hidden_desktop

    found = hidden_desktop.windows(pids) if pids else []
    if not found:
        return ""
    return "shown" if any(window.on_a_monitor for window in found) else "parked"


def _shown_elsewhere():
    """Return whether our Chrome at another address than HOST has a window on his screen.

    He may be using it, so nothing ends it that he has not asked for, but for the idle close and a
    card's own switch, open_on_screen(), which puts its window in the place of his.
    OSError when Windows cannot be read; without such a Chrome it is not asked.
    """
    return _on_his_desktop(_elsewhere()) == "shown"


def where():
    """Return where the debug Chrome is: 'off', 'hidden', 'parked' or 'shown'. Blocking.

    'hidden' is on its own desktop, never on screen; 'parked' is on the person's desktop but off
    every monitor; 'shown' is on a monitor, or minimised from one.

    OSError when that cannot be told: Windows cannot be read, or the port is open but after
    WINDOW_WAIT_SECONDS no window of its process has been seen. Only the Chrome of find_chrome()
    counts: another program on the port has no window here, whatever it shows.
    """
    from services import hidden_desktop

    deadline = time.monotonic() + WINDOW_WAIT_SECONDS
    while port_open():  # asked after the last look too: a Chrome that has closed by then is off
        if time.monotonic() > deadline:
            raise OSError(f"port {PORT} is open, but no browser window was found for it")
        pids = _own_pids()
        on_his_desktop = _on_his_desktop(pids)
        if on_his_desktop:
            return on_his_desktop
        if hidden_desktop.windows(pids, desktop_name()):
            return "hidden"
        time.sleep(0.25)
    return "off"


def wait_for_port(seconds=WAIT_SECONDS):
    """Poll until the port opens or the time is up. True when it is open."""
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if port_open():
            return True
        time.sleep(0.25)
    return port_open()


def wait_while_closing(seconds=CLOSING_LIMIT_SECONDS):
    """Blocking. Return once no close and no switch is under way, or when the time is up."""
    return _not_closing.wait(seconds)


def closing():
    """Return True while a close or a switch is under way. Never waits."""
    return not _not_closing.is_set()


def busy():
    """Return True while a read of this server uses Chrome, or a switch is under way.

    Also while the window on the person's screen is open for a read, or a hidden start is under
    way. A close for being idle is not busy. Never waits for any of them.
    """
    if _switch_lock.locked():  # first: a switch that ends now has counted its window already
        return True
    with _lock:
        return _users > 0 or _shown_for > 0


@contextlib.contextmanager
def on_screen_read():
    """Mark what runs inside as the read that the window on the person's screen was opened for.

    The mark goes along into the read's own tasks and asyncio.to_thread(), and nowhere else.
    """
    token = _marked.set(True)
    try:
        yield
    finally:
        _marked.reset(token)


def may_use_shown():
    """Return True for a read with the mark: inside on_screen_read(), or by SHOWN_ENV."""
    return _marked.get() or os.environ.get(SHOWN_ENV) == "1"


def _shown_when_settled():
    """Wait out a close or a switch; return how many reads the window on his screen is open for.

    None when it is still under way after CLOSING_LIMIT_SECONDS. Both are looked at in one hold
    of _lock, so for a caller that holds in_use() no switch begins after the answer.
    """
    deadline = time.monotonic() + CLOSING_LIMIT_SECONDS
    wait_while_closing()
    while True:
        with _lock:
            if _not_closing.is_set():
                return _shown_for
        if time.monotonic() >= deadline:
            return None
        time.sleep(0.25)


def ensure_running(wait=WAIT_SECONDS):
    """Blocking. Have Chrome running for a read, and say how that went.

    'running' (already up), 'started' (launched and the port opened), 'no-chrome', 'failed', TAKEN
    or ON_HIS_SCREEN. Waits first for a close that is under way, so a read that arrives during one
    starts a fresh Chrome; one that does not end is 'failed'. ON_HIS_SCREEN is for a read without
    the mark while a window is open on the person's screen, for another read or his own; else such
    a read gets start_hidden(). A read with the mark never starts Chrome: he has closed the
    window, and he could not see a new one. It hears TAKEN too. The caller holds in_use().
    """
    shown_for = _shown_when_settled()
    if shown_for is None:
        return "failed"
    marked = may_use_shown()
    if shown_for and not marked:
        return ON_HIS_SCREEN
    if not marked:
        return start_hidden(wait)
    if not port_open():
        return "failed"
    return TAKEN if taken() else "running"


def why_not(answer):
    """Return the sentence for the person for ensure_running()'s answer; "" with a browser.

    Ask it inside the read itself: a read with the mark was to use a window on the screen, and
    never starts Chrome, so its "failed" is that window gone.
    """
    if answer in ("running", "started"):
        return ""
    if answer == "failed" and may_use_shown():
        return WINDOW_GONE
    if answer == ON_HIS_SCREEN:
        with _lock:
            if _shown_for:  # a robot check or a sign-in waits there: he must not close it
                return ANOTHER_READS
    return NO_BROWSER.get(answer, NO_BROWSER["failed"])


async def connect(playwright, tries=3, delay=1.0):
    """Attach Playwright to the debug Chrome.

    The port can open a moment before the DevTools endpoint answers, so a refused attach is
    retried a couple of times before the error is raised.
    """
    last = None
    for _ in range(tries):
        try:
            return await playwright.chromium.connect_over_cdp(CDP_URL)
        except Exception as exc:  # the caller decides what a failed attach means
            last = exc
            await asyncio.sleep(delay)
    raise last


@contextlib.asynccontextmanager
async def new_tab():
    """Open a new tab in the debug Chrome, closed again on the way out."""
    from playwright import async_api  # here: plain-Python callers load this module without it

    async with async_api.async_playwright() as pw:
        browser = await connect(pw)
        context = browser.contexts[0] if browser.contexts else await browser.new_context()
        page = await context.new_page()
        try:
            yield page
        finally:
            with contextlib.suppress(async_api.Error):
                await page.close()


@contextlib.contextmanager
def in_use():
    """Held around every read that needs the debug Chrome.

    From before ensure_running() to the end of the read (a child process that attaches to Chrome
    included). Never blocks; usable from the event loop and from worker threads.
    """
    global _users, _last_used
    with _lock:
        _users += 1
    try:
        yield
    finally:
        with _lock:
            _users -= 1
            _last_used = time.monotonic()


def _idle():
    """True when nothing uses Chrome, none has for IDLE_CLOSE_SECONDS and no close is under way.

    The caller holds _lock.
    """
    unused = time.monotonic() - _last_used
    return _users == 0 and unused >= IDLE_CLOSE_SECONDS and _not_closing.is_set()


def _send_browser_close(timeout=5.0):
    """Send DevTools' Browser.close over the browser websocket.

    One HTTP upgrade and one masked text frame, so no package is needed. Raises OSError when the
    program at HOST is not the Chrome of find_chrome(), which is then sent nothing; OSError,
    http.client.HTTPException, ValueError, KeyError or IndexError when DevTools does not take it.
    """
    if not _own(at_host=True)[0]:
        raise OSError(f"the program on port {PORT} is not the debug Chrome")
    # not urllib: a system proxy must never see this
    conn = http.client.HTTPConnection(HOST, PORT, timeout=timeout)
    try:
        conn.request("GET", "/json/version")
        ws_url = json.loads(conn.getresponse().read())["webSocketDebuggerUrl"]
    finally:
        conn.close()
    # ws://127.0.0.1:9222/devtools/browser/<id>
    path = "/" + ws_url.split("://", 1)[1].split("/", 1)[1]
    key = base64.b64encode(os.urandom(16)).decode()
    with socket.create_connection((HOST, PORT), timeout=timeout) as sock:
        sock.sendall(
            (
                f"GET {path} HTTP/1.1\r\nHost: {HOST}:{PORT}\r\n"
                "Upgrade: websocket\r\nConnection: Upgrade\r\n"
                f"Sec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n"
            ).encode()
        )
        reply = sock.recv(1024)
        if not reply.startswith(b"HTTP/1.1 101"):
            raise ValueError(f"DevTools refused the websocket: {reply[:60]!r}")
        # under 126 bytes: one-byte length
        payload = json.dumps({"id": 1, "method": "Browser.close"}).encode()
        mask = os.urandom(4)
        masked = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
        sock.sendall(bytes([0x81, 0x80 | len(payload)]) + mask + masked)
        # the answer, or Chrome dropping the line as it goes; either is fine
        with contextlib.suppress(OSError):
            sock.recv(1024)


def _wait_while(going_on, what):
    """Wait while going_on() is true; TimeoutError, saying `what`, after CLOSE_WAIT_SECONDS."""
    deadline = time.monotonic() + CLOSE_WAIT_SECONDS
    while going_on():
        if time.monotonic() > deadline:
            raise TimeoutError(what)
        time.sleep(0.25)


def _still_ending():
    """Return which of the processes noted in _ending still run, and their program file.

    One that Windows tells nothing about counts as ended. With none noted, Windows is not asked.
    """
    with _lock:
        pids, exe = _ending
    if not pids:
        return _NOBODY
    from services import processes

    return processes.running(pids, exe), exe


def _note(ending):
    """Make `ending`, (process ids, program file), the note of the Chrome that is ending."""
    global _ending
    with _lock:
        _ending = ending


def _wait_for_the_old():
    """Wait until the Chrome noted in _ending has ended; TimeoutError if it does not.

    A start beside it would be handed to it. The note is emptied either way: the person's own
    Chrome is the same program, and once Windows has given it an old id, waiting for that id
    would never end. So it costs one start at most.
    """
    try:
        _wait_while(lambda: _still_ending()[0],
                    f"its program still runs after {CLOSE_WAIT_SECONDS} s")
    finally:
        _note(_NOBODY)


def _end_elsewhere():
    """End our Chrome at another address than HOST, by its process; TimeoutError if it runs on.

    One there that is not ours for certain is left alone. Whether it is a window of his is for the
    caller to ask: _shown_elsewhere().
    """
    from services import processes

    pids = _elsewhere()
    if not pids:
        return
    log.warning("The debug Chrome is not at %s:%s but at another address, where no read reaches "
                "it: its process is ended", HOST, PORT)
    for pid in pids:
        processes.kill_tree(pid)
    _wait_while(_elsewhere, f"its process at another address still runs after "
                            f"{CLOSE_WAIT_SECONDS} s")


def _close_and_settle():
    """Close Chrome gracefully and wait until its port is shut; one of _CLOSE_ERRORS if not.

    First ours at another address than HOST is ended; with nothing at HOST that is all. At HOST
    another tool's Chrome is asked nothing and noted nowhere: OSError, also when it is only one of
    several there. One that cannot be told may be ours, and is closed. The processes of ours are
    noted before it is asked, so a close that gives up leaves them noted; one that worked leaves
    only those that have not ended yet.
    """
    _end_elsewhere()
    if not port_open():
        return
    own = _own(at_host=True)
    if own[0]:
        if any(whose(pid) == ANOTHERS for pid in own[0]):
            raise OSError(f"the Chrome on port {PORT} is another tool's, by its profile folder, "
                          "so it stays open")
        _note(own)
    _send_browser_close()
    _wait_while(lambda: port_open(0.5),
                f"port {PORT} still open {CLOSE_WAIT_SECONDS} s after Browser.close")
    time.sleep(CLOSE_SETTLE_SECONDS)
    _note(_still_ending())


def _left_alone(pids):
    """Look once at the Chrome of processes `pids`: True when it may be closed for being idle.

    A window on his screen goes by a clock of its own, never by the last read: reads that were
    turned away say nothing about him. The clock starts when the window is first seen there, and
    again whenever it is in front while a key or the mouse was used in the last
    IDLE_CLOSE_SECONDS. Any other Chrome goes by _idle(); one seen for the first time may be about
    to draw his window, so it has its clock too. OSError when Windows cannot be read.
    """
    global _seen, _seen_since
    from services import hidden_desktop

    shown = _on_his_desktop(pids) == "shown"
    now = time.monotonic()
    if pids and ((pids, shown) != _seen
                 or (shown and hidden_desktop.in_front(pids, IDLE_CLOSE_SECONDS))):
        _seen, _seen_since = (pids, shown), now
    if pids and now - _seen_since < IDLE_CLOSE_SECONDS:
        return False
    with _lock:
        return shown or _idle()


def close_if_idle():
    """Blocking. Close the debug Chrome when it has been idle for IDLE_CLOSE_SECONDS.

    Idle: nothing holds in_use(), and nothing has for that long; for a window on his screen see
    _left_alone(). Returns 'closed', 'busy' (in use, used recently, already closing, or Windows
    cannot be read just now), 'not-running' or 'failed'. Never raises. Whether a read uses it is
    asked again under the lock just before closing, and from then until Chrome is gone (plus
    CLOSE_SETTLE_SECONDS) ensure_running() waits, so a read that starts during the decision either
    stops the close or gets a freshly started Chrome.
    """
    global _last_used, _seen_since
    # imported here: the tools folder's scripts import this module too
    from util.logutil import warn_once

    with _lock:
        if closing():
            return "busy"
        idle = _idle()
    if not port_open() and not _elsewhere():
        return "not-running" if idle else "busy"
    pids = frozenset(_own_pids())
    try:
        if not _left_alone(pids):
            return "busy"
    except OSError as exc:  # it could be his window: look again at the next tick
        warn_once(log, "looking whether the debug Chrome is idle", exc)
        return "busy"
    # only what was looked at is closed; and a read may have started meanwhile
    if frozenset(_own_pids()) != pids or not _claim():
        return "busy"
    try:
        _close_and_settle()
        log.info("Closed the debug Chrome after %s idle seconds", IDLE_CLOSE_SECONDS)
        return "closed"
    except _CLOSE_ERRORS as exc:
        warn_once(log, "closing the idle debug Chrome", exc)
        return "failed"
    finally:
        with _lock:
            # a failed close is tried again only after another idle stretch
            _last_used = _seen_since = time.monotonic()
        _not_closing.set()


def _close_leftover():
    """Blocking. Close a Chrome that is parked off the screen, left by an app that has ended.

    Close only: nothing is started. One on his screen, one on its hidden desktop, one a read uses
    and another program are left alone. One exception: beside another Chrome on the port that is
    parked, ours on its hidden desktop is closed too, at either address. Never raises.
    """
    with _switch_lock:
        if not port_open() or not _claim():
            return
        try:
            if _on_his_desktop(_own_pids()) == "parked":
                _close_for_good()
        except OSError as exc:
            log.warning("Could not look for a debug Chrome left over at start-up: %s", exc)
        finally:
            _not_closing.set()


async def idle_close_loop():
    """Background task of services/lifecycle.py: close a leftover, then look for an idle Chrome.

    The leftover once, at the start; an idle one every IDLE_CHECK_SECONDS.
    """
    await asyncio.to_thread(_close_leftover)
    while True:
        await asyncio.sleep(IDLE_CHECK_SECONDS)
        await asyncio.to_thread(close_if_idle)


# ---- a start in a stated place, and the switch to his screen and back


def _place(seconds=0):
    """Return where()'s answer, asked again for `seconds` while it has none; then its reason.

    where() says 'off' while HOST is shut. A window of ours that is on his screen all the same, at
    another address, is 'shown': what follows an 'off' would end it.
    """
    deadline = time.monotonic() + seconds
    while True:
        try:
            place = where()
            return "shown" if place == "off" and _shown_elsewhere() else place
        except OSError as exc:
            if time.monotonic() >= deadline:
                return f"unknown ({exc})"
        time.sleep(0.25)


def _close_for_good():
    """Close our Chrome if there is one; True when its port is shut and its program has ended.

    With the port shut already, ours at another address is still ended, and the program of an
    earlier close waited for. Never raises: a close that fails is logged.
    """
    try:
        _close_and_settle()
        _wait_for_the_old()
        return True
    except _CLOSE_ERRORS as exc:
        log.warning("Closing the debug Chrome failed (%s: %s)", type(exc).__name__, exc)
        return False


def _start_at(place, wait=WAIT_SECONDS):
    """Start Chrome 'hidden' or 'shown'; True when it is seen there. Else ours is closed again.

    Another tool's Chrome that took the port stays open. So does a window of ours on his screen at
    another address than HOST: he may have worked in it since it came up. With HOST shut, or while
    taken(), a start is no success, wherever ours is: no read reaches it. A port that is not open
    after `wait` is waited for once more, only to close what comes up. A Chrome that comes up later
    still, and that window, are left to the idle close, the last net.
    """
    if not launch(visible=place == "shown"):
        log.warning("The debug Chrome could not be started (%s)", place)
        return False
    if wait_for_port(wait):
        found = _place(START_LOOK_SECONDS)
        if found == "shown" and not port_open():
            found = f"shown at another address, with port {PORT} shut"
        if found == place and taken():
            found = f"beside another program, which holds {HOST}:{PORT}"
        if found == place:
            return True
    else:
        found = f"not on port {PORT} after {wait} s"
        wait_for_port(wait)
    # what is not ours stays open; _close_for_good() then logs why
    log.warning("The debug Chrome was started to be %s, but is %s: closed again if it is ours",
                place, found)
    try:
        his = _shown_elsewhere()
    except OSError:  # it could be his window
        his = True
    if his:
        log.warning("Its window on his screen, at another address than %s, stays open", HOST)
    else:
        _close_for_good()
    return False


def start_hidden(wait=WAIT_SECONDS):
    """Blocking. Have Chrome running on its hidden desktop, and say how that went.

    'running' (it was there), 'started', 'no-chrome', 'failed', ON_HIS_SCREEN or TAKEN. The caller
    holds in_use(), which keeps a switch from beginning in between. Waits first for a close, a
    switch or another hidden start that is under way, and before a start for the program of the
    last close to end. TAKEN comes before any look for a window: see taken(). One parked off the
    screen, by the version before, is used as it is. One in a window on his screen is
    ON_HIS_SCREEN. One whose place cannot be told for START_LOOK_SECONDS, or that does not end, is
    'failed'; a start that failed is TAKEN when another program is why. Whatever is there is left
    alone, with one exception: with HOST shut, ours at another address and not on his screen is
    ended first, or it would be handed the start. Nothing is started beside what is at HOST.
    """
    with _switch_lock:
        if _shown_when_settled() is None:
            log.warning("The debug Chrome was not started hidden: a close did not end")
            return "failed"
        if taken():
            return TAKEN
        # a while: the server's Chrome may have no window yet when a child program asks
        place = _place(START_LOOK_SECONDS)
        if place in ("hidden", "parked"):
            return "running"
        if place == "shown":
            _note(_own())  # he is told to close it: the next start waits for its program to end
            return ON_HIS_SCREEN
        if place != "off":
            log.warning("The debug Chrome was not started hidden: it is %s already", place)
            return "failed"
        if not find_chrome():
            return "no-chrome"
        try:
            _end_elsewhere()
            _wait_for_the_old()
        except TimeoutError as exc:
            log.warning("The debug Chrome was not started hidden: the old one has not ended (%s)",
                        exc)
            return "failed"
        return "started" if _start_at("hidden", wait) else TAKEN if taken() else "failed"


def _claim():
    """True when no read uses Chrome and no close is under way; every new read then waits.

    The caller sets _not_closing again when it is done, and all but the idle close hold
    _switch_lock.
    """
    with _lock:
        free = _users == 0 and _not_closing.is_set()
        if free:
            _not_closing.clear()
    return free


def _switch():
    """Close Chrome and open it on his screen: 'opened' or None. The caller has the claim."""
    global _shown_for
    try:
        if not (_close_for_good() and _start_at("shown")):
            return None
        _note(_own())  # he may close it himself
        with _lock:  # before the reads that wait may look
            _shown_for = 1
        return "opened"
    finally:
        _not_closing.set()


def _join():
    """Count one more read in, if the window is still there: 'joined' or None.

    The caller holds _switch_lock, so the count cannot change while where() is asked. With HOST
    shut there is nothing to share: no read reaches a window at another address.
    """
    global _shown_for
    place = _place() if port_open() else f"not at {HOST}:{PORT}"
    if place != "shown":
        log.warning("The window on his screen cannot be shared: it is %s", place)
        return None
    with _lock:
        _shown_for += 1
    return "joined"


def open_on_screen(seconds=SWITCH_WAIT_SECONDS, give_up=None):
    """Blocking. Have Chrome in a window on the person's screen: 'opened', 'joined' or None.

    'joined' when it is open for another read already. None, with the reason in the log, when it
    did not come up where a read reaches it (its window may then stay on his screen until the idle
    close), when he has closed it, or when the reads under way did not end within `seconds`;
    `give_up`, a threading.Event, ends that wait early. After 'opened' or 'joined' the caller must
    call close_on_screen() once. The caller must not hold in_use().
    """
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline and not (give_up and give_up.is_set()):
        # Let go between two tries: a read that is waited for may need it, in start_hidden().
        if _switch_lock.acquire(blocking=False):
            try:
                if _shown_for:
                    return _join()
                if _claim():
                    return _switch()
            finally:
                _switch_lock.release()
        time.sleep(0.25)
    log.warning("The debug Chrome was not opened on his screen: the wait for other reads ended")
    return None


def close_on_screen():
    """Blocking. One read is done with the window on his screen; the last one closes it.

    Never raises. A window he has closed himself is fine. One that will not close is logged and
    stays until the idle close; until then a read hears ON_HIS_SCREEN.
    """
    global _shown_for
    with _switch_lock:
        with _lock:
            last = _shown_for == 1
            _shown_for = max(_shown_for - 1, 0)
            if last:  # in the same hold: a new read waits for the close, and is not turned away
                _not_closing.clear()
        if last:
            try:
                _close_for_good()
            finally:
                _not_closing.set()


# ---- the person's own script: a window he opens and closes himself


def _unless_read(act):
    """Return act()'s answer, made while no new read gets in; 'reading' when a read is under way.

    The script is another program than the server, so a read is known by its connection to the
    port. The browser's own end of one does not count.
    """
    from services import processes

    with _switch_lock:
        if not _claim():
            return "reading"
        try:
            own = _own_pids()
            if own and processes.connected_pids(PORT) - own:
                return "reading"
            return act()
        finally:
            _not_closing.set()


def show():
    """Blocking. Open Chrome in a window on the person's screen, for himself, and say how it went.

    'opened'; 'there' (it was on his screen already: brought to the front, never closed);
    'reading' (a read is under way, nothing was touched); or 'failed', also when it cannot be told
    where it is. After 'failed' its window can still be on his screen, at another address. Nobody
    is counted for this window: he closes it, or the idle close does.
    """
    return _unless_read(_show_now)


def _show_now():
    """Do show()'s work."""
    from services import hidden_desktop

    place = _place(START_LOOK_SECONDS)
    if place == "shown":
        with contextlib.suppress(OSError):  # it is there, in front or not
            hidden_desktop.bring_to_front(_own_pids())
        return "there"
    if place not in ("off", "hidden", "parked"):
        log.warning("The debug Chrome was not opened on his screen: it is %s", place)
        return "failed"
    return "opened" if _close_for_good() and _start_at("shown") else "failed"


def close():
    """Blocking. Close Chrome wherever it is: 'closed', 'off', 'reading' or 'failed'.

    'reading' as in show(). Another program or another tool's Chrome on the port is sent nothing:
    'failed'. The next read starts Chrome again.
    """
    return _unless_read(_close_now)


def _close_now():
    """Do close()'s work."""
    if not port_open() and not _elsewhere():
        return "off"
    return "closed" if _close_for_good() else "failed"
