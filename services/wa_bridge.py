"""The WhatsApp bridge as a process: starting, watching, linking, pausing and stopping the Baileys sidecar.
Messages in and replies out are in services/whatsapp.py; the state (token, process) is appstate.wa."""

import asyncio
import http.client
import logging
import os
import subprocess
import time
import urllib.request

import httpx

from appstate import wa
from util.runtime import rt
from services.processes import shutting_down
from services.transcribe import voice_enabled
import settings
from settings import (
    PROJECT_ROOT,
    WA_MAX_CHARS,
    WA_SIDECAR_PORT,
    WA_VOICE_MAX_BYTES,
    WA_VOICE_MAX_SECONDS,
)
from util.logutil import warn_once

log = logging.getLogger("assistant.whatsapp")


def start_whatsapp():
    folder = os.path.join(PROJECT_ROOT, "whatsapp-baileys")
    script = os.path.join(folder, "bridge.mjs")
    if not settings.config.get("whatsapp_enabled"):
        return False
    if not os.path.isdir(os.path.join(folder, "node_modules")):
        log.error(
            "WhatsApp enabled but not installed: run `npm install` in the whatsapp-baileys folder."
        )
        return False
    env = dict(
        os.environ,
        ASSISTANT_WA_TOKEN=wa.token,
        ASSISTANT_WA_PORT=str(WA_SIDECAR_PORT),
        ASSISTANT_WA_MAX_CHARS=str(WA_MAX_CHARS),
        ASSISTANT_WA_VOICE_MAX_SECONDS=str(WA_VOICE_MAX_SECONDS),
        ASSISTANT_WA_VOICE_MAX_BYTES=str(WA_VOICE_MAX_BYTES),
        ASSISTANT_WA_VOICE="1"
        if voice_enabled()
        else "0",  # off: the bridge does not download voice notes at all
        ASSISTANT_URL=f"http://127.0.0.1:{settings.SERVER_PORT}",
    )
    try:
        wa.proc = subprocess.Popen(["node", script], cwd=folder, env=env)
    except OSError as e:  # node not on PATH etc. (review #12): the server must still start
        log.error("WhatsApp bridge not started: %s: %s", type(e).__name__, e)
        return False
    log.info(
        "WhatsApp bridge starting. First run only: open http://localhost:%s/wa/pair and scan the code.",
        settings.SERVER_PORT,
    )
    return True


# Exit codes the bridge uses when a restart cannot help (bridge.mjs EXIT_* constants).
WA_FATAL_EXIT_CODES = {
    2: "logged out: the link check at start sets whatsapp-baileys\\auth_state aside "
    "(not deleted) and opens /wa/pair to scan",
    3: "connection replaced by another bridge instance",
    4: "bad session: if the link check at start sees it, whatsapp-baileys\\auth_state "
    "is set aside (not deleted) and /wa/pair opens to scan",
}


_last_exit = {"code": None}  # the bridge's last exit code the watchdog saw, for ensure_linked


async def wa_watchdog_loop():
    """Restart the bridge when it dies (review #12), backoff 5 s -> 5 min, reset once it has lived a minute."""
    backoff, started = 5, time.time()
    while True:
        await asyncio.sleep(10)
        if (
            wa.paused_until and time.monotonic() >= wa.paused_until
        ):  # a backup pause nobody lifted (R-LIF-19)
            log.warning("[WhatsApp] the backup pause ran out; resuming the bridge.")
            resume_bridge()
            started = time.time()
        proc = wa.proc
        if proc is None or proc.poll() is None:
            if proc is not None and time.time() - started > 60:
                backoff = 5
            continue
        rc = proc.returncode
        _last_exit["code"] = rc
        wa.proc = None
        if shutting_down.is_set():  # STOP or RESTART ended it on purpose
            continue
        if (
            wa.paused_until
        ):  # a backup ended it on purpose: no restart, whatever the exit code (R-LIF-18)
            continue
        if rc in WA_FATAL_EXIT_CODES:
            log.error(
                "[WhatsApp] bridge exited (%s): %s. Not restarting.", rc, WA_FATAL_EXIT_CODES[rc]
            )
            return
        log.warning("[WhatsApp] bridge exited (%s); restarting in %s s.", rc, backoff)
        await asyncio.sleep(backoff)
        backoff = min(300, backoff * 2)
        started = time.time()
        start_whatsapp()


LINK_POLL_SECONDS = 1.0  # how often ensure_linked looks at the bridge while it waits


def reset_link_check():
    """Forget that the link check ran, so the next ensure_linked runs again (a new start, or a test)."""
    wa.link_ran = False
    wa.link_result = None


def _link_answer(state, reason, remember=True):
    """The answer of ensure_linked. A real result is kept for the health part; a skip is not, so it
    never hides an earlier "pairing"."""
    answer = {"state": state, "reason": reason}
    if remember:
        wa.link_result = dict(answer)
    return answer


def _link_left_alone():
    """Why the link check must not act now (a stop, a restart he asked for, a backup pause), or None."""
    if shutting_down.is_set():
        return "The page is stopping or restarting on purpose."
    if wa.paused_until and time.monotonic() < wa.paused_until:
        return "A backup has WhatsApp paused."
    return None


async def _bridge_ready():
    """True when the bridge's health answer says ready. The answer is read, never kept or logged."""
    try:
        r = await rt.http_client.get(
            f"http://127.0.0.1:{WA_SIDECAR_PORT}/health",
            headers={"x-assistant-token": wa.token},
            timeout=3,
        )
        body = r.json()
    except Exception:  # noqa: BLE001 - any failure just means the bridge is not ready
        return False
    return isinstance(body, dict) and bool(body.get("ready"))


def _set_aside_pairing():
    """Move whatsapp-baileys\\auth_state to auth_state.dead-YYYYMMDD-HHMMSS (never delete it).
    Returns None when done, else a short reason it could not be moved."""
    auth = os.path.join(PROJECT_ROOT, "whatsapp-baileys", "auth_state")
    if not os.path.isdir(auth):
        return None
    dead = f"{auth}.dead-{time.strftime('%Y%m%d-%H%M%S')}"
    try:
        os.rename(auth, dead)
    except OSError as e:
        log.error("[WhatsApp] the dead pairing folder could not be set aside (%s).", type(e).__name__)
        return "The old pairing folder could not be set aside, so nothing was changed."
    log.info("[WhatsApp] the dead pairing folder was set aside as %s.", os.path.basename(dead))
    return None


def _picked_browser():
    """Return the browser picked at Setup (data\\setup-browser.txt), or None when none is, or it is gone."""
    try:
        with open(os.path.join(PROJECT_ROOT, "data", "setup-browser.txt"), encoding="utf-8-sig") as f:
            exe = f.read().strip()
    except (OSError, UnicodeDecodeError):
        return None
    return exe if os.path.isfile(exe) else None


def _open_pair_page():
    """Open her code page in the picked browser, else in Chrome, else in Windows' own default one.

    Never the bridge's own page, never the token."""
    from services.chrome_debug import find_chrome

    # started outside the server's tree, so Stop or Restart never closes the person's Chrome
    # (R-INS-79); it still raises when no browser could be started
    from util import detached

    page = f"http://localhost:{settings.SERVER_PORT}/wa/pair"
    picked = _picked_browser()
    if picked:
        detached.start([picked, page])
    elif find_chrome():
        detached.start([find_chrome() or "chrome.exe", page])
    elif not detached.open_url(page):
        raise OSError("no web browser could be opened")


def _show_pair_page(open_page):
    """Open the page once. Returns a note for the answer when it could not be opened, else ''."""
    try:
        (open_page or _open_pair_page)()
    except Exception as e:  # noqa: BLE001 - a page that will not open must not stop the link process
        warn_once(log, "opening the WhatsApp code page", e)
        return " The code page could not be opened."
    return ""


def _link_after_exit(code, open_page):
    """The bridge has ended. Act on its exit code: 2 and 4 get a fresh pairing, anything else is told."""
    if code == 3:
        return _link_answer("failed", "Another app is holding the WhatsApp link, so nothing was changed.")
    if code not in (2, 4):
        if code is None:
            return _link_answer("failed", "The bridge is not running.")
        return _link_answer("failed", f"The bridge stopped (exit code {code}); the watchdog starts it again.")
    problem = _set_aside_pairing()
    if problem:
        return _link_answer("failed", problem)
    _last_exit["code"] = None
    if not start_whatsapp():
        return _link_answer("failed", "The old pairing was set aside but the bridge would not start again.")
    note = _show_pair_page(open_page)
    return _link_answer(
        "pairing", "The old pairing was set aside; scan the code on your phone." + note
    )


async def ensure_linked(open_page=None, wait_s=30.0):
    """Make sure WhatsApp is linked when her page starts; if it is not, run the process that links it.

    Returns {"state": "linked" | "pairing" | "skipped" | "failed", "reason": <short plain string>}.
    Once per start. A scan needs the owner's phone, so "pairing" means the process was started for him.
    Neither the pairing code nor the per-run token is returned, logged or given to open_page.
    """
    if not settings.config.get("whatsapp_enabled"):
        return _link_answer("skipped", "WhatsApp is turned off in settings.", remember=False)
    why = _link_left_alone()
    if why:
        return _link_answer("skipped", why, remember=False)
    if wa.link_ran:
        return _link_answer("skipped", "The link check already ran since the page started.", remember=False)
    wa.link_ran = True
    deadline = time.monotonic() + wait_s
    while True:
        why = _link_left_alone()
        if why:
            return _link_answer("skipped", why, remember=False)
        proc = wa.proc
        if proc is None or proc.poll() is not None:
            code = _last_exit["code"] if proc is None else proc.poll()
            return _link_after_exit(code, open_page)
        if await _bridge_ready():
            return _link_answer("linked", "WhatsApp is linked.")
        if time.monotonic() >= deadline:
            break
        await asyncio.sleep(LINK_POLL_SECONDS)
    note = _show_pair_page(open_page)
    return _link_answer("pairing", "The bridge is up but not paired; scan the code on your phone." + note)


def bridge_graceful_stop(wait_s=3.0):
    """Sync (runs in the STOP thread): POST /shutdown to the bridge and give it up to `wait_s` to exit on its own.
    Whatever is still alive afterwards is caught by the taskkill sweep in services.killswitch.kill_channels."""
    proc = wa.proc
    if not proc or proc.poll() is not None:
        return
    try:
        req = urllib.request.Request(
            f"http://127.0.0.1:{WA_SIDECAR_PORT}/shutdown",
            method="POST",
            headers={"x-assistant-token": wa.token},
            data=b"",
        )
        urllib.request.urlopen(req, timeout=3).close()
    except (OSError, ValueError, http.client.HTTPException) as e:
        warn_once(log, "asking the bridge to stop", e)
        return
    deadline = time.time() + wait_s
    while time.time() < deadline and proc.poll() is None:
        time.sleep(0.1)


PAUSE_MAX_SECONDS = 300  # a backup pause nobody lifts ends by itself after this long (R-LIF-19)


async def pause_bridge():
    """For a backup (CL-079): close the bridge cleanly, hold the watchdog back, and answer only once the process has
    ended, so the files it keeps open (its log, its sign-in state) can be copied whole. R-LIF-17, R-LIF-18."""
    wa.paused_until = (
        time.monotonic() + PAUSE_MAX_SECONDS
    )  # first: the watchdog must not restart what we end
    proc = wa.proc
    was_running = bool(proc and proc.poll() is None)
    if was_running:
        await stop_bridge()
        for _ in range(50):
            if proc.poll() is not None:
                break
            await asyncio.sleep(0.1)
        else:
            proc.kill()
            for _ in range(20):
                if proc.poll() is not None:
                    break
                await asyncio.sleep(0.1)
    return {
        "ok": True,
        "was_running": was_running,
        "stopped": proc is None or proc.poll() is not None,
    }


def resume_bridge():
    """Lift a backup pause. Starts the bridge only when none is running: two bridges make WhatsApp refuse both. R-LIF-19."""
    wa.paused_until = 0.0
    proc = wa.proc
    if proc is not None and proc.poll() is None:
        return {"ok": True, "started": False}
    return {"ok": True, "started": bool(start_whatsapp())}


async def stop_bridge():
    """Shutdown path (lifespan): let the bridge close the WhatsApp socket and flush creds before it is killed (review #65)."""
    proc = wa.proc
    if proc and proc.poll() is None:
        try:
            await rt.http_client.post(
                f"http://127.0.0.1:{WA_SIDECAR_PORT}/shutdown",
                headers={"x-assistant-token": wa.token},
                timeout=3,
            )
        except (httpx.HTTPError, OSError) as e:
            warn_once(log, "asking the WhatsApp bridge to stop", e)
        for _ in range(30):
            if proc.poll() is not None:
                break
            await asyncio.sleep(0.1)
        else:
            proc.terminate()
