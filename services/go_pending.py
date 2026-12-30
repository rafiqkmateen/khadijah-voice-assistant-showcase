"""Which question is waiting for a bare "go": only the most recent one, so one "go" never answers two.

Restart Claude and Flush System Resources both ask a question that a spoken "go" answers. Each calls arm()
when it asks; each takes a "go" only when latest() names it (R-FLU-04, R-CLR-01)."""

import threading
import time

WINDOW_SECONDS = 600

_lock = threading.Lock()
_armed = {}


def reset_for_tests():
    """Forget every question."""
    with _lock:
        _armed.clear()


def arm(name, now=None):
    """Note that `name` has just asked its question."""
    with _lock:
        _armed[name] = time.time() if now is None else now


def disarm(name):
    """Forget the question of `name` once it is answered."""
    with _lock:
        _armed.pop(name, None)


def latest(now=None, window=WINDOW_SECONDS):
    """The name of the most recent question still inside `window` seconds, or None."""
    now = time.time() if now is None else now
    with _lock:
        live = {name: at for name, at in _armed.items() if 0 <= now - at <= window}
    return max(live, key=live.get) if live else None
