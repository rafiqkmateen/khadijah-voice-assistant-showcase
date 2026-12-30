"""Her live face, the server's side: starting and watching the face service (voice/face_live_server.py), and sending the page
the frames it makes for each spoken chunk (Guide 17.64). Used only while a local voice engine speaks WAV and the service is ready;
in every other case the page plays the loop it has today and nothing here runs.

The face service runs in the MuseTalk folder's own Python (settings.FACE_LIVE_PYTHON), listens on 127.0.0.1 only and answers only a
request carrying this run's token, which is made fresh at every start and never printed.

It switches itself off for a while when it cannot keep up (a render slower than settings.FACE_LIVE_MIN_FPS) or fails, and the next
replies simply use the loop: the page is told per reply (`face`: true on the first message) whether frames are coming."""

import asyncio
import base64
import logging
import os
import secrets
import struct
import subprocess
import time

import httpx

import appstate
import settings
from services.processes import kill_tree, listening_pids, shutting_down, stop_tree
from util.errors import WS_GONE
from util.logutil import warn_once
from util.runtime import rt

log = logging.getLogger("assistant.face")

_token = secrets.token_urlsafe(24)
_proc = None
_stopping = False  # set at shutdown: a restart still running in a thread then starts nothing
_state = {"ready": False, "fps": None, "checked": 0.0}
_degraded = {"until": 0.0, "why": ""}
_recent_fps = []  # frames a second of the last renders of a second or more
_active = {}  # reply id -> its FaceReply: lets a cancel find it, and keeps its task from being collected while it works
_notices = set()  # the "back to the loop" messages in flight (a task is only kept alive by a reference)
FRAMES_PER_MESSAGE = 6  # pictures sent to the page together
DEGRADE_SECONDS = 300  # how long the loop is used after a render too slow to be live
FAIL_SECONDS = 60  # ... after a render that failed
LOADING_TIMEOUT = httpx.Timeout(90.0, connect=3.0)


def _url(path):
    return f"http://127.0.0.1:{settings.FACE_LIVE_PORT}{path}"


def available():
    """True when this PC has the face software in place: her prepared face, the mouth model's folder and its Python."""
    return all(
        os.path.exists(p)
        for p in (
            settings.FACE_LIVE_PYTHON,
            settings.FACE_LIVE_SCRIPT,
            settings.FACE_LIVE_MUSETALK_DIR,
            settings.FACE_LIVE_AVATAR_DIR,
            settings.FACE_LIVE_MATTE,
            settings.FACE_LIVE_MAKE_WEBM,
        )
    )


def enabled():
    """On by itself where the face software is installed, off everywhere else; "face_live": false in config.json turns it off
    where it is installed (a machine that is too busy). No setting is needed on the machine that has it."""
    if settings.config.get("face_live") is False:
        return False
    return available()


def start_face():
    """Starts the face service when this PC has it. Returns True when it was started."""
    global _proc
    if _stopping or not enabled():
        return False
    for pid in listening_pids(settings.FACE_LIVE_PORT):  # a service left by a crashed server holds the port with a token nobody knows
        if pid != os.getpid():
            kill_tree(pid)
    env = dict(
        os.environ,
        ASSISTANT_FACE_PORT=str(settings.FACE_LIVE_PORT),
        ASSISTANT_FACE_TOKEN=_token,
        FACE_MUSETALK_DIR=settings.FACE_LIVE_MUSETALK_DIR,
        FACE_AVATAR_DIR=settings.FACE_LIVE_AVATAR_DIR,
        FACE_MATTE=settings.FACE_LIVE_MATTE,
        FACE_MAKE_WEBM=settings.FACE_LIVE_MAKE_WEBM,
        FACE_REST_FRAME=str(settings.FACE_LIVE_REST_FRAME),
        PYTHONIOENCODING="utf-8",
        TQDM_DISABLE="1",
        HF_HUB_DISABLE_SYMLINKS_WARNING="1",
    )
    try:
        _proc = subprocess.Popen(
            [settings.FACE_LIVE_PYTHON, "-u", settings.FACE_LIVE_SCRIPT], cwd=settings.FACE_LIVE_MUSETALK_DIR, env=env
        )
    except OSError as e:  # the server must still start without her live face
        print(f"  Face: the face service was not started: {type(e).__name__}: {e}", flush=True)
        return False
    if _stopping:  # the shutdown began while this ran in a thread: end what was just started
        kill_tree(_proc.pid)
        return False
    _state.update(ready=False, fps=None)
    print("  Face: her live face (MuseTalk) starting", flush=True)
    return True


async def face_watchdog_loop():
    """Every few seconds: restarts the service when it dies (backing off 5 s to 5 min, reset once it has lived a minute) and
    notes whether it is ready, so a reply can decide at once whether to send frames."""
    backoff, started, tried, missed = 5, time.time(), time.time(), 0
    while True:
        await asyncio.sleep(5)
        proc = _proc
        if proc is None:
            if enabled() and time.time() - tried > 60:  # it could not be started at boot: try again now and then
                tried = started = time.time()
                await asyncio.to_thread(start_face)  # it ends a leftover service on the port: slow, and not on the event loop
            continue
        if proc.poll() is not None:
            _state.update(ready=False, fps=None)
            if shutting_down.is_set():  # STOP or RESTART ended it on purpose
                continue
            print(f"  Face: the face service exited ({proc.returncode}); restarting in {backoff} s.", flush=True)
            await asyncio.sleep(backoff)
            backoff = min(300, backoff * 2)
            started = time.time()
            await asyncio.to_thread(start_face)
            continue
        if time.time() - started > 60:
            backoff = 5
        try:
            r = await rt.http_client.get(_url("/health"), headers={"x-assistant-token": _token}, timeout=8.0)
            body = r.json() if r.status_code == 200 else {}
            _state.update(ready=bool(body.get("ready")), fps=body.get("fps"), checked=time.time())
            missed = 0
        except (httpx.HTTPError, OSError, ValueError):
            missed += 1  # a render in progress can make one answer slow: not ready only after two misses in a row
            if missed >= 2:
                _state.update(ready=False)


async def stop_face():
    """Shutdown path (lifespan). The STOP button does not come here: it kills the service by its port (services/killswitch.py)."""
    global _stopping
    _stopping = True  # before _proc is read: a start still running in a thread then ends its own
    await stop_tree(_proc, kill_tree)


def usable(audio):
    """True when frames can be made for this audio now: the service is ready, has not been switched off for a while, and the
    audio is a WAV (the local voices make WAV; ElevenLabs makes MP3, which the face service does not take)."""
    return bool(audio) and audio[:4] == b"RIFF" and _state["ready"] and time.time() >= _degraded["until"]


def _degrade(seconds, why):
    _degraded.update(until=time.time() + seconds, why=why)
    print(f"  Face: live face paused for {seconds // 60 or 1} min ({why}); replies use the loop meanwhile", flush=True)


class _PageGone(Exception):
    """The page's socket closed while frames were being sent."""


AHEAD_SHARE = 0.75  # the next chunk's render starts once this share of the one before is made, so its pictures are ready at the boundary


def _expected_pictures(wav):
    """How many pictures a WAV of this length makes (25 a second), or 0 when its header cannot be read."""
    try:
        rate = int.from_bytes(wav[24:28], "little")
        channels = int.from_bytes(wav[22:24], "little") or 1
        return max(0, int((len(wav) - 44) / (rate * 2 * channels) * 25)) if rate > 0 else 0
    except (ValueError, ZeroDivisionError):
        return 0


class FaceReply:
    """The frames of one reply, chunk by chunk, sent to the page as the face service makes them. The next chunk's render starts when
    the one before is mostly made, so the voice's next piece finds its pictures ready; the voice itself is made meanwhile."""

    def __init__(self, ws, reply_id):
        self.ws, self.reply_id = ws, reply_id
        self.jobs = asyncio.Queue()
        self.send_lock = asyncio.Lock()  # two chunks' messages never interleave inside one send
        self.running = 0  # renders going at this moment
        self.task = asyncio.create_task(self._run())
        _active[reply_id] = self
        self.task.add_done_callback(lambda _t: _active.pop(reply_id, None) if _active.get(reply_id) is self else None)

    def add_chunk(self, index, wav):
        self.jobs.put_nowait((index, wav))

    def end(self):
        """No more chunks: the task finishes its queue and stops (it is not cancelled, the last chunk's frames still go out)."""
        self.jobs.put_nowait(None)

    def cancel(self, tell_page=False):
        """The reply was cancelled (Escape, a newer message): stop at once; closing the request stops the render too. With `tell_page`
        the page that is still playing this reply is told to go back to the loop (Escape and a page that left need no word)."""
        self.task.cancel()
        if tell_page:
            notice = asyncio.create_task(self._tell_stopped())
            _notices.add(notice)
            notice.add_done_callback(_notices.discard)

    async def _tell_stopped(self):
        try:
            await self._send(chunk=0, last=True, ok=False, total=0)
        except _PageGone:
            pass

    async def _send(self, **fields):
        try:
            async with self.send_lock:
                await self.ws.send_json({"type": "face_frames", "id": self.reply_id, **fields})
        except WS_GONE as e:  # its own error, so a page that went away is never mistaken for a failed render (WS_GONE holds OSError)
            raise _PageGone() from e

    async def _run(self):
        tasks = []
        try:
            while True:
                job = await self.jobs.get()
                if job is None:
                    break
                ahead = asyncio.Event()
                task = asyncio.create_task(self._render(job[0], job[1], ahead))
                tasks.append(task)
                waiter = asyncio.create_task(ahead.wait())
                await asyncio.wait({waiter, task}, return_when=asyncio.FIRST_COMPLETED)  # the next chunk waits for this one to be mostly made
                waiter.cancel()
                if task.done() and task.exception() is not None:
                    raise task.exception()
            await asyncio.gather(*tasks)
        except _PageGone:
            return
        finally:
            for t in tasks:
                if not t.done():
                    t.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)

    async def _render(self, index, wav, ahead):
        started, count, ok, first_at, answered, overlapped = time.time(), 0, False, None, False, False
        batch = []
        expected = _expected_pictures(wav)
        self.running += 1
        try:
            async with rt.http_client.stream(
                "POST",
                _url("/render"),
                params={"start": "rest" if index == 0 else "next"},
                content=wav,
                headers={"x-assistant-token": _token},
                timeout=LOADING_TIMEOUT,
            ) as resp:
                if resp.status_code != 200:
                    print(f"  Face: the face service answered {resp.status_code} for chunk {index}", flush=True)
                    _degrade(FAIL_SECONDS, f"it answered {resp.status_code}")
                else:
                    answered = True
                    buf = b""
                    async for part in resp.aiter_bytes():
                        buf += part
                        while len(buf) >= 4:
                            (size,) = struct.unpack(">I", buf[:4])
                            if size == 0:
                                ok, buf = True, b""
                                break
                            if len(buf) < 4 + size:
                                break
                            batch.append(base64.b64encode(buf[4 : 4 + size]).decode("ascii"))
                            buf = buf[4 + size :]
                            count += 1
                            if first_at is None:
                                first_at = time.time()
                            if self.running > 1:
                                overlapped = True
                            if expected and count >= expected * AHEAD_SHARE:
                                ahead.set()
                            if len(batch) >= FRAMES_PER_MESSAGE:
                                await self._send(chunk=index, first=count - len(batch), frames=batch)
                                batch = []
                        if ok:
                            break
            if answered and not ok:  # the stream ended without its closing marker: the service failed part-way
                print(f"  Face: the picture stream for chunk {index} ended early", flush=True)
                _degrade(FAIL_SECONDS, "its picture stream ended early")
            if batch:
                await self._send(chunk=index, first=count - len(batch), frames=batch)
            await self._send(chunk=index, last=True, ok=ok, total=count)
        except (httpx.HTTPError, OSError) as e:
            warn_once(log, "face render request", e)
            print(f"  Face: the face service request failed ({type(e).__name__}); this reply uses the loop from here", flush=True)
            _degrade(FAIL_SECONDS, type(e).__name__)
            await self._send(chunk=index, last=True, ok=False, total=count)
        finally:
            self.running -= 1
            ahead.set()  # a chunk that is over, failed or cancelled never holds the next one back
        steady = time.time() - first_at if first_at is not None else 0
        if ok and not overlapped and count >= settings.FACE_LIVE_MIN_FPS and steady > 0:  # only a render that had the card to itself says how fast it is
            # The speed that decides whether she can be live is the rate after the first picture; the wait for that one (the voice's
            # features, about 0.7 s) is covered by the page's hold, so it is not counted against a short chunk.
            rate = (count - 1) / steady
            _recent_fps.append(rate)
            del _recent_fps[:-3]
            average = sum(_recent_fps) / len(_recent_fps)
            print(f"  Face: chunk {index}: {count} pictures, first after {first_at - started:.1f} s, then {rate:.0f} a second", flush=True)
            if len(_recent_fps) >= 2 and average < settings.FACE_LIVE_MIN_FPS:
                _recent_fps.clear()
                _degrade(DEGRADE_SECONDS, f"{average:.0f} pictures a second is too slow to be live")


def cancel_reply(reply_id=None, ws=None, tell_page=False):
    """Stops the pictures of one reply, or of every reply on one page (a cancel with no id, a new message): the render in progress is
    dropped at once, which lets the service go to the next reply instead of finishing a chunk nobody will see. A page's replies are
    never cancelled by another page's socket closing."""
    for rid, reply in list(_active.items()):
        if (reply_id is None or rid == reply_id) and (ws is None or reply.ws is ws):
            reply.cancel(tell_page)


def begin_reply(ws, reply_id, first_audio):
    """A FaceReply for this reply, or None when frames cannot be made now (the page then plays the loop, as before). A new reply
    always ends the pictures of any earlier one on that page first. A PC without the face software, or with it switched off, says nothing."""
    if not enabled():
        return None
    cancel_reply(ws=ws, tell_page=True)
    conn = appstate.active_conn
    if conn and conn.get("ws") is ws and conn.get("face") is False:  # the page said it does not want pictures (the sphere look, reduced motion)
        _say_loop("the page said it does not want pictures")
        return None
    if not usable(first_audio):
        _say_why_not(first_audio)
        return None
    return FaceReply(ws, reply_id)


_said = {"at": 0.0}


def _say_loop(why):
    """One line in the log, at most every half minute, when a reply gets no pictures although the face software is installed."""
    if time.time() - _said["at"] < 30:
        return
    _said["at"] = time.time()
    print(f"  Face: this reply plays the loop: {why}", flush=True)


def _say_why_not(audio):
    if not (audio and audio[:4] == b"RIFF"):
        return
    _say_loop("the face service is not ready" if not _state["ready"] else f"it is switched off for a while ({_degraded['why']})")
