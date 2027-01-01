"""her own voice: starting and watching the local speech server (OmniVoice, voice/omnivoice_voice_server.py, in its own
Python) and asking it for each spoken chunk. Used only while settings.VOICE_ENGINE is "omni"; voice/tts.py calls synthesize().

The speech server runs in OmniVoice's own Python (settings.OMNIVOICE_PYTHON), listens on 127.0.0.1 only and answers
only a request carrying this run's token, which is made fresh at every start and never printed."""

import asyncio
import json
import logging
import os
import secrets
import subprocess
import time
import urllib.request

import httpx

from services.processes import kill_tree, listening_pids, shutting_down, stop_tree
from util.runtime import rt
import settings
from util.logutil import warn_once
from util.tool_ticks import tool_on

log = logging.getLogger("assistant.voice")

_token = secrets.token_urlsafe(24)
_proc = None
_stopping = False  # set at shutdown: a restart still running in a thread then starts nothing
_said_loading = False  # "still loading" is printed once per start, not once per chunk
_unready = False  # the last request to the speech server failed or was told it is still loading


VOICE_LOAD_WAIT_SECONDS = 1800  # setup 1.0.16: from its first start (which also downloads the model); then the backup
VOICE_HOLD_SECONDS = 120  # the longest one reply is held for it; past this that reply is silent
_load_until = 0.0
_loaded = False  # it has said it is ready once, so it is not asked again
_hold_ran_out = False  # one reply waited the whole hold: later ones are not held


def _start_wait():
    global _load_until
    _load_until = _load_until or time.monotonic() + VOICE_LOAD_WAIT_SECONDS  # a restart does not begin it again


async def loading() -> bool:
    """True only while the own voice is still on its way: its program was started and is still running, it has not said
    it is ready or that it cannot load, and the wait is not over. Anything else lets the backup speak."""
    global _loaded
    if _loaded or _proc is None or _proc.poll() is not None or time.monotonic() >= _load_until:
        return False
    try:
        reply = await rt.http_client.get(_url("/health"), headers={"x-assistant-token": _token}, timeout=2.0)
        answer = reply.json()
    except (httpx.HTTPError, OSError):
        return True  # running but not answering yet: its libraries are still being read
    except ValueError:
        return False
    if not isinstance(answer, dict) or not answer.get("ok", True):
        return False
    _loaded = bool(answer.get("ready"))
    return not _loaded


async def wait_loaded():
    global _hold_ran_out
    if _hold_ran_out:
        return
    until = time.monotonic() + VOICE_HOLD_SECONDS
    while time.monotonic() < until and await loading():
        await asyncio.sleep(1)
    _hold_ran_out = time.monotonic() >= until


def unready() -> bool:
    """True when the last spoken piece came back empty because the speech server is not ready; the page then says so."""
    return _unready and settings.VOICE_ENGINE == "omni"  # the flag is only kept fresh by this module's own requests


def _url(path):
    return f"http://127.0.0.1:{settings.PERSONAL_VOICE_PORT}{path}"


def probe_ready(timeout) -> bool | None:
    """Asks the speech server's /health whether its model is loaded: True or False, or None when no local engine is her voice.
    Blocking: services/health.py runs it in a thread. Unlike unready(), it needs no reply to have been spoken first."""
    if settings.VOICE_ENGINE != "omni" or not tool_on("voice", settings.config):  # none is in use
        return None
    req = urllib.request.Request(_url("/health"), headers={"x-assistant-token": _token})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            body = json.loads(r.read(4096) or b"{}")
    except (OSError, ValueError):  # off, still starting or crashed: not ready
        return False
    return bool(isinstance(body, dict) and body.get("ready"))


def start_voice():
    """Starts the speech server when OmniVoice is the voice engine. Returns True when it was started."""
    global _proc, _said_loading
    if _stopping or settings.VOICE_ENGINE != "omni" or not tool_on("voice", settings.config):
        return False
    python = settings.OMNIVOICE_PYTHON
    speed = settings.OMNIVOICE_SPEED
    script = os.path.join(settings.PROJECT_ROOT, "voice", "omnivoice_voice_server.py")
    words = os.path.splitext(settings.PERSONAL_VOICE_SAMPLE)[0] + ".txt"
    for path, what in (
        (python, "OmniVoice's Python"),
        (settings.PERSONAL_VOICE_SAMPLE, "the voice sample"),
        (words, "the voice sample's words"),
        (script, "the speech server script"),
    ):
        if not os.path.isfile(path):
            print(f"  Voice: {what} not found at {path} - replies are silent unless an ElevenLabs backup key is saved", flush=True)
            return False
    # A speech server left by a crashed server still holds the port with a token nobody knows: every /speak would
    # then answer 403 until The STOP button. The face service clears its port the same way.
    for pid in listening_pids(settings.PERSONAL_VOICE_PORT):
        if pid != os.getpid():
            kill_tree(pid)
    env = dict(
        os.environ,
        PERSONAL_VOICE_PORT=str(settings.PERSONAL_VOICE_PORT),
        PERSONAL_VOICE_TOKEN=_token,
        PERSONAL_VOICE_SAMPLE=settings.PERSONAL_VOICE_SAMPLE,
        PERSONAL_VOICE_SPEED=str(speed),
        PYTHONIOENCODING="utf-8",
        TQDM_DISABLE="1",  # no progress bars in the server window
        HF_HUB_DISABLE_SYMLINKS_WARNING="1",
    )
    try:
        _proc = subprocess.Popen(
            [python, "-u", script], cwd=settings.OMNIVOICE_DIR, env=env
        )
    except OSError as e:  # the server must still start without its voice
        print(f"  Voice: speech server not started: {type(e).__name__}: {e}", flush=True)
        return False
    if _stopping:  # the shutdown began while this ran in a thread: end what was just started
        kill_tree(_proc.pid)
        return False
    _said_loading = False
    _start_wait()
    print("  Voice: her own voice (OmniVoice) starting", flush=True)
    return True


async def voice_watchdog_loop():
    """Restarts the speech server when it dies, backing off 5 s to 5 min, reset once it has lived a minute."""
    backoff, started = 5, time.time()
    while True:
        await asyncio.sleep(10)
        proc = _proc
        if proc is None or proc.poll() is None:
            if proc is not None and time.time() - started > 60:
                backoff = 5
            continue
        if shutting_down.is_set():  # STOP or RESTART ended it on purpose
            continue
        print(f"  Voice: speech server exited ({proc.returncode}); restarting in {backoff} s.", flush=True)
        await asyncio.sleep(backoff)
        backoff = min(300, backoff * 2)
        started = time.time()
        await asyncio.to_thread(start_voice)  # it looks up and ends a leftover server on the port: slow, and not on the event loop


async def stop_voice():
    """Shutdown path (lifespan). The STOP button does not come here: it kills the server by its port (services/killswitch.py)."""
    global _stopping
    _stopping = True  # before _proc is read: a start still running in a thread then ends its own
    await stop_tree(_proc, kill_tree)


async def synthesize(text: str) -> bytes:
    """WAV bytes for one chunk in her voice, or b"" on any failure (the reply then goes on silently for that chunk)."""
    global _said_loading, _unready
    try:
        resp = await rt.http_client.post(
            _url("/speak"),
            json={"text": text},
            headers={"x-assistant-token": _token},
            timeout=httpx.Timeout(settings.PERSONAL_VOICE_TIMEOUT_SECONDS, connect=3.0),
        )
    except (httpx.HTTPError, OSError) as e:
        warn_once(log, "speech server request", e)
        print(f"  TTS EXCEPTION: {type(e).__name__}: {e}", flush=True)
        _unready = True
        return b""
    body = resp.content
    print(f"  TTS chunk status: {resp.status_code}, size: {len(body)}", flush=True)
    if resp.status_code == 200:
        _unready = False
        return body  # WAV; the page decodes it as it does any audio
    if resp.status_code == 503:
        _unready = True
        if not _said_loading:
            _said_loading = True
            print("  Voice: the own voice is not ready - this reply is silent unless an ElevenLabs backup key is saved", flush=True)
        return b""
    print(f"  TTS error body: {body[:300].decode('utf-8', 'replace')}", flush=True)
    _unready = True  # any other answer is no sound either; the next good chunk clears it
    return b""
