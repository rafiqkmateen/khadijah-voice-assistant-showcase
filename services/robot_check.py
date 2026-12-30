"""When a site shows its robot check, open a browser window and wait for the person (CL-080).

She never passes the check herself: while she waits she sends no click and no key, and she changes
nothing about how her Chrome looks to the site.

The reads use a browser on its hidden desktop, which has no window to show: a read that meets the
check there ends at once, and read_with_person() reads once more in a window on the person's
screen. It tells the person which site is asking; ask_person() reads the page title in that read
until the check is gone, and the read carries on. If the person does not pass it in WAIT_SECONDS,
the read ends with the plain note. The window is closed after the read, however it ended.

Used by services/cinema.py and services/coming_soon.py (their tab-wait helper), by routes/graph.py
for their two cards, and by services/gemini_usage.py and its reader, gemini_usage_scrape.py. The
other readers that run as their own programs (usage scrape, market query, card run, IBKR script)
cannot reach the page to tell the person, so they are not covered.
"""

import asyncio
import contextlib
import contextvars
import logging
import threading

from services import chrome_debug
from services.broadcast import broadcast

log = logging.getLogger("assistant.robot_check")

WAIT_SECONDS = 300  # how long she waits for the person to pass the check (R-CIN-10)
POLL_SECONDS = 2  # how often the page title is read while waiting
TICK = 1.0  # how often run_with_budget counts the read's own time
CLOSING_SECONDS = 40  # how long the app's stop waits for a window that is opening to be gone

# A reader that is its own program prints this line when its page needs the person.
SIGN_IN_MARK = "ASSISTANT-NEEDS-THE-PERSON"


class SignInNeeded(RuntimeError):
    """The page needs the person, and the browser is hidden: there is no window to show."""


class _Episode:
    """One stretch of waiting, shared by every read that meets the check during it (R-CIN-12)."""

    def __init__(self):
        """No one is waiting."""
        self.count = 0  # reads inside ask_person right now
        # an asyncio.Event, set by the read that showed the window when it is finished
        self.done = None
        self.passed = False
        self.hidden = False  # there was no window to show


_episode = _Episode()


class _Budget:
    """One read's own clock; `waiting` is how many of its waits for the person are running."""

    def __init__(self):
        """Not waiting."""
        self.waiting = 0


_budget = contextvars.ContextVar("robot_check_budget", default=None)


class _Needed:
    """Which site stopped one read_with_person() read because the browser is hidden."""

    def __init__(self):
        """No site did."""
        self.site = None


_needed = contextvars.ContextVar("robot_check_needed", default=None)
_kept = set()  # tasks that must end by themselves: asyncio alone does not hold on to a task


def _keep(work):
    """Run a coroutine as a task that is not lost when nobody waits for it."""
    task = asyncio.create_task(work)
    _kept.add(task)
    task.add_done_callback(_kept.discard)
    return task


async def _move(page, on_screen):
    """Have the window of `page` on the screen, or (False) off it. No window is ever moved.

    With chrome_debug's mark the window was opened on the screen. Without it the browser is
    hidden: there is nothing to put away, and showing it is SignInNeeded, which a reader that is
    its own program also tells the server by the line SIGN_IN_MARK. The Gemini reader calls it by
    this name and with both answers, the person's own copy of that reader too.
    """
    if chrome_debug.may_use_shown() or not on_screen:
        return
    if _needed.get() is None:
        print(SIGN_IN_MARK, flush=True)
    raise SignInNeeded("the page needs the person, and the browser is hidden")


async def _show(page):
    """Bring the blocked tab to the front of the window on the screen: True when it is there.

    SignInNeeded when the browser is hidden.
    """
    try:
        await _move(page, True)
        await page.bring_to_front()
        return True
    except SignInNeeded:
        raise
    except Exception as exc:  # no window, no point waiting: the read ends with the plain note
        log.warning("Could not bring the blocked tab to the front: %s: %s",
                    type(exc).__name__, str(exc)[:120])
        return False


async def _announce(site):
    """Tell the open page, by voice and on the event log, who is asking and for how long."""
    minutes = max(1, round(WAIT_SECONDS / 60))
    site = site[:1].upper() + site[1:]
    await broadcast(
        {
            "type": "need_you",
            "site": site,
            "spoken": f"{site} wants a robot check. "
            "Please click it in the window that just opened.",
            "detail": f"{site} is asking whether you are a person. "
            "Click the check in the assistant's browser window; it waits "
            f"{minutes} minutes.",
        }
    )


async def ask_person(page, site, still_blocked):
    """The page is showing a robot check. Wait, in the window on the screen, for it to go.

    `still_blocked(page)` is an async function: True while the check is on the page. Returns True
    when the check is gone (the read may carry on), False when the wait ran out or the tab could
    not be shown. R-CIN-09 to 12.

    Without chrome_debug's mark the browser is hidden: False at once, and read_with_person() is
    told the site. With the mark the window is on the screen and the person has been told: only
    the tab is brought to the front, and a window he closes is False.
    """
    episode = _episode
    marked = chrome_debug.may_use_shown()
    first = episode.count == 0
    episode.count += 1
    budget = _budget.get()
    if budget is not None:
        budget.waiting += 1
    if first:
        episode.done = asyncio.Event()
        episode.passed = episode.hidden = False
    done = episode.done
    try:
        if first:
            if not await _show(page):
                return False
            loop = asyncio.get_running_loop()
            deadline = loop.time() + WAIT_SECONDS
            while loop.time() < deadline:
                if not await still_blocked(page):
                    episode.passed = True
                    break
                await asyncio.sleep(POLL_SECONDS)
            return episode.passed
        # Another read is showing the window: wait for it to end, then look at this tab again.
        await asyncio.wait_for(done.wait(), WAIT_SECONDS + POLL_SECONDS + 5)
        if not episode.passed:
            return False
        await page.reload()
        return not await still_blocked(page)
    except SignInNeeded:
        episode.hidden = True
        return False
    except asyncio.TimeoutError:
        return False
    except Exception:
        if marked and page.is_closed():  # he closed the window himself
            return False
        raise
    finally:
        if first:
            done.set()
        needed = _needed.get()
        if episode.hidden and needed is not None:  # every read of the episode, first or joined
            needed.site = site
        episode.count -= 1
        if budget is not None:
            budget.waiting -= 1


def person_needed(site):
    """Say that the read under way needs the person at `site`: read_with_person() reads once more.

    For a read whose page is open in another program. Outside read_with_person(), and in its
    second read, it does nothing.
    """
    needed = _needed.get()
    if needed is not None:
        needed.site = site


async def read_with_person(read, state, tell=True):
    """Answer a card by `read()`; if a hidden browser met a check, once more on the screen.

    `read` is the card's own async function without arguments, `state` its appstate record
    (running, last_run). The browser is opened again as a window on the person's screen, he is
    told, and `read()` runs a second time, never a third. The window is closed after it, however
    it ended. When the window does not open, the first answer stands. With tell=False nothing is
    said here: the caller tells him in its own words.
    """
    needed = _Needed()
    token = _needed.set(needed)
    try:
        answer = await read()
    finally:
        _needed.reset(token)
    if needed.site is None:
        return answer
    opened = None
    state.running = True  # the card asked again during the switch: "A check is already running."
    try:
        try:
            opened = await _open_window()
            if opened is None:
                return answer
            # who joined a window has been told by the read that opened it
            if tell and opened == "opened":
                await _announce(needed.site)
        finally:
            state.running = False  # from here on it is the second read's own
        state.last_run = 0.0  # the pause between two reads does not hold for this one
        with chrome_debug.on_screen_read():
            return await read()
    finally:
        if opened:  # in a task of its own, which a second cancel does not end
            await asyncio.shield(_keep(asyncio.to_thread(chrome_debug.close_on_screen)))


async def _open_window():
    """Return chrome_debug.open_on_screen()'s answer; a cancel ends its wait and undoes it."""
    give_up = threading.Event()
    opening = _keep(asyncio.to_thread(chrome_debug.open_on_screen, give_up=give_up))
    try:
        return await asyncio.shield(opening)
    except asyncio.CancelledError:
        give_up.set()
        _keep(_close_if_opened(opening))  # the thread cannot be stopped: wait for its answer
        raise


async def _close_if_opened(opening):
    """Wait for an opening nobody waits for any more; close the window if it came up."""
    if await opening:
        await asyncio.to_thread(chrome_debug.close_on_screen)


async def finish_closing(seconds=CLOSING_SECONDS):
    """For the app's stop: wait until no window is still being opened or closed for a read.

    At most `seconds`. Never raises: what goes wrong there is the log's.
    """
    if _kept:
        await asyncio.wait(set(_kept), timeout=seconds)


async def run_with_budget(coro, seconds):
    """Like asyncio.wait_for(coro, seconds), but the wait for the person is not counted.

    Raises asyncio.TimeoutError when the read's own time is used up; the read is then cancelled
    before this returns. R-CIN-12.
    """
    budget = _Budget()
    token = _budget.set(budget)
    try:
        # the task copies the context now, so it sees this read's own budget
        task = asyncio.ensure_future(coro)
    finally:
        _budget.reset(token)
    used = 0.0
    try:
        while True:
            done, _ = await asyncio.wait({task}, timeout=TICK)
            if done:
                return task.result()
            if not budget.waiting:
                used += TICK
            if used >= seconds:
                raise asyncio.TimeoutError
    finally:
        if not task.done():
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError, Exception):
                await task
