"""When the page's wait ends by itself (R-STP-48): its tab is closed, or it is left alone.

One job: keep the times. The page holds one request open (GET /api/open) for as long as its tab
lives; the browser closes that connection with the tab, however the tab goes, so nothing has to be
said and no timer of the page is asked (a browser slows those down in a tab at the back). The
goodbye (POST /api/bye) is a second sign of the same.

"gone": the page was shown, no tab holds its request, and nothing was heard from it for
gone_seconds. A request only starts that time again, so a late one of a closed page does not keep
the wait going, while a reload opens a new held request well inside it.
"timed_out": no use for idle_seconds. The held request and the goodbye are not use.
A tab the browser unloads to save memory closes its connection too, and counts as closed.
Neither ends the wait while a Save runs or waits its turn.
"""

import contextlib
import select
import threading
import time

clock = time.monotonic
LOOK_SECONDS = 0.5  # how often a held request looks whether the page's server has closed
BEAT_SECONDS = 15  # a few bytes this often, so no browser takes a quiet request for a dead one
SLEPT_SECONDS = 5  # the watch looks every second at most: a longer gap is a computer that slept
# the browser opens a held request that was cut again after this many milliseconds
HELLO = b"retry: 1000\n\n"
BEAT = b":\n\n"


class PageLife:
    """The times of one page session; `lock` also guards `closed`, which the server sets."""

    def __init__(self, idle_seconds, gone_seconds, save_seconds):
        """Start with a page that was not shown yet."""
        self.idle_seconds = float(idle_seconds)
        self.gone_seconds = float(gone_seconds)
        self.save_seconds = float(save_seconds)
        self.lock = threading.Lock()
        self.closed = False
        self.saves = 0  # Saves that run or wait their turn (saving())
        self._save_began = None  # when the one that runs got its turn
        self._shown = False  # a browser was given the page, so a tab is to hold its request
        self._holds = 0  # held requests open now
        self._used = self._heard = self._looked = clock()

    def used(self):
        """Note a request of the page itself: it is in use."""
        with self.lock:
            self._used = self._heard = clock()

    def shown(self):
        """Note that a browser was given the page: from now on a tab is to hold its request."""
        with self.lock:
            self._shown, self._heard = True, clock()

    def goodbye(self):
        """Note the goodbye of a tab; another one that holds its request keeps the page open."""
        self.shown()

    @contextlib.contextmanager
    def held(self):
        """One held request: a tab is open, in use or not."""
        with self.lock:
            self._shown, self._heard = True, clock()
            self._holds += 1
        try:
            yield
        finally:
            with self.lock:  # the time counts from when the end was seen
                self._holds -= 1
                self._heard = clock()

    def looked(self):
        """Note a look of the watch; a sleep of the computer counts toward neither time."""
        with self.lock:
            now = clock()
            slept = now - self._looked
            if slept > SLEPT_SECONDS:
                self._heard = now  # the browser may have to open its request again
                self._used = min(now, self._used + slept)
            self._looked = now

    def is_time(self, outcome):
        """Whether the time for "gone" or "timed_out" is up and no Save runs; under `lock`."""
        now, began = clock(), self._save_began
        if self.saves and (began is None or now - began < self.save_seconds):
            return False
        if outcome == "gone":
            return (self._shown and not self._holds
                    and now - self._heard >= self.gone_seconds)
        return now - self._used >= self.idle_seconds

    @contextlib.contextmanager
    def saving(self, turn):
        """One Save: the page stays open while it waits its `turn` (a lock) and runs."""
        with self.lock:
            if self.closed:
                raise ConnectionError("the page is closed")
            self.saves += 1
        try:
            with turn:
                self._save_began = clock()
                try:
                    yield
                finally:
                    self._save_began = None
        finally:
            with self.lock:  # the times count from here
                self.saves -= 1
                self._used = self._heard = clock()


def still_there(connection, seconds):
    """Wait up to that long; False once the other end of a held request has closed it."""
    readable, _, _ = select.select([connection], [], [], seconds)
    if not readable:
        return True
    try:
        return bool(connection.recv(1024))
    except OSError:
        return False


def hold(life, connection, send):
    """Keep one held request open until its tab or the page's server closes."""
    send(HELLO)
    beat = clock()
    while not life.closed and still_there(connection, LOOK_SECONDS):
        if clock() - beat >= BEAT_SECONDS:
            send(BEAT)
            beat = clock()
