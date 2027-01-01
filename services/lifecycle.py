"""Start-up and shut-down of the background work. So far that is the health audit and the calendar warm-up behind
/api/ready, the WhatsApp bridge and its watchdog, her voice and the live face, the idle close of the hidden browser,
and on the way out the hidden browser's driver, any Claude Usage or Gemini Usage read, and a window
that is still opening for a read.
app.py's lifespan calls startup() and shutdown() (review finding 109).
A loop that belongs to a group switched off in config.json (features.py) is never started."""

import asyncio
import logging
import threading
import time

import appstate
import features
import settings
from appstate import usage_scrape
from services import chrome_debug, face_live, gemini_usage, missions, robot_check
from services.briefing import briefing_loop
from services.patch_check import patch_check_loop
from services.peripherals import battery_check
from services.personal_voice import start_voice, stop_voice, voice_watchdog_loop
from services.killswitch import last_saves
from services.health import health_loop, mark_tasks_loaded, warm_calendar
from services.telemetry import machine_loop
from services.transcribe import mic_enabled
from services.transcribe import preload as preload_voice_model
from services.transcribe import shutdown as stop_transcribe
from services.wa_bridge import ensure_linked, start_whatsapp, stop_bridge, wa_watchdog_loop
from util.asynctasks import task_done
from util.logutil import warn_once

log = logging.getLogger("assistant.lifecycle")

_tasks = []
_link_task = None  # the one-off WhatsApp link check; kept apart from _tasks (those are the loops)


def _watch_bridge_again():
    """The watchdog ends for good after a logout code. If ensure_linked has just started a new bridge,
    start the watchdog again so that bridge is watched (a watchdog that is still running is left alone)."""
    old = next((t for t in _tasks if t.get_name() == "wa-watchdog"), None)
    if old is None or not old.done():
        return
    _tasks.remove(old)
    task = asyncio.create_task(wa_watchdog_loop(), name="wa-watchdog")
    task.add_done_callback(task_done)
    _tasks.append(task)


async def _link_at_start():
    """Run the WhatsApp link check once. A crash is logged and never reaches start-up."""
    try:
        result = await ensure_linked()
    except Exception as e:  # boundary: a broken check must not break start-up
        warn_once(log, "WhatsApp link check", e)
        return
    if not isinstance(result, dict):
        return
    log.info("WhatsApp link check: %s. %s", result.get("state"), result.get("reason"))
    if result.get("state") == "pairing":
        _watch_bridge_again()


async def _warm_digest():
    """Reads the local weather, rates and headlines once at start so the first reply finds them saved instead of
    waiting for the cold fetches (about 4 s). A failure only means the first reply fetches them itself."""
    if not features.enabled("local_digest"):
        return
    started = time.perf_counter()
    try:
        from services.cartagena_digest import get_digest_data_soft

        data = await asyncio.to_thread(get_digest_data_soft)
        log.info("Digest: warm-up %s in %.1fs", "finished" if data else "got nothing", time.perf_counter() - started)
    except Exception as e:  # boundary: a down feed must not stop start-up
        warn_once(log, "local news digest warm-up", e)


async def startup():
    global _link_task
    start_whatsapp()  # a no-op while whatsapp_enabled is false in config.json
    if settings.config.get("whatsapp_enabled"):  # checks the link in the background; never awaited here
        _link_task = asyncio.create_task(_link_at_start(), name="wa-link")
        _link_task.add_done_callback(task_done)
    start_voice()  # a no-op unless the chosen engine is a local one (omni)
    face_live.start_face()  # her live face (MuseTalk), only where it is installed
    mark_tasks_loaded(len(appstate.TASKS_INFO))  # app.py's lifespan ran refresh_data() just before this
    threading.Thread(target=machine_loop, name="machine-telemetry", daemon=True).start()  # feeds the top-centre readout
    # (name, coroutine function, on): the function is only called for a loop that is on, so no coroutine is left unawaited.
    for name, loop, on in (
        ("wa-watchdog", wa_watchdog_loop, True),
        ("voice-watchdog", voice_watchdog_loop, True),  # itself a no-op while the speech server was never started
        ("face-watchdog", face_live.face_watchdog_loop, face_live.enabled()),
        ("chrome-idle", chrome_debug.idle_close_loop, True),  # closes the hidden browser after five idle minutes
        ("health", health_loop, True),
        ("voice-model", preload_voice_model, bool(settings.config.get("whatsapp_enabled")) or mic_enabled()),  # loads the speech model once
        ("calendar-warm", warm_calendar, True),
        ("briefing", briefing_loop, True),  # the 7 AM WhatsApp brief; sends only while whatsapp_enabled is true
        ("digest-warm", _warm_digest, True),
        ("battery", battery_check, True),  # the Bluetooth batteries: after start-up, then every 30 s
        ("patch-check", patch_check_loop, True),  # weekly read-only check; sends nothing while patch_check_notify is false  # reads the local digest once; does nothing while its group is off
    ):
        if not on:
            log.info("%s not started: its group is switched off in config.json", name)
            continue
        task = asyncio.create_task(loop(), name=name)
        task.add_done_callback(task_done)
        _tasks.append(task)
    # The WhatsApp copy of the shutdown notice (CL-341): this laptop only, never packaged.
    try:
        from services import shutdown_send
    except ImportError:
        pass
    else:
        task = asyncio.create_task(shutdown_send.shutdown_send_loop(), name="shutdown-notice")
        task.add_done_callback(task_done)
        _tasks.append(task)


async def shutdown():
    global _link_task
    stop_transcribe()  # voice notes still queued for the speech model are dropped, not started
    link, _link_task = _link_task, None
    if link is not None:  # first, so it cannot start a watchdog while the others stop
        link.cancel()
        await asyncio.gather(link, return_exceptions=True)
    # the reads the Claude Usage and Gemini Usage cards started: cancelling one kills its process
    reads = [read for read in (usage_scrape.task, gemini_usage.running_read())
             if read is not None and not read.done()]
    for t in (*_tasks, *reads):
        t.cancel()
    # wait until they have really stopped (finding 109)
    await asyncio.gather(*_tasks, *reads, return_exceptions=True)
    last_saves()  # before the slow stops below
    # a window that was still opening for a read: nobody else would close it
    await robot_check.finish_closing()
    try:  # review #36: stop Playwright before the process dies
        from services import browser_tools

        await browser_tools.close()
    except Exception as e:
        warn_once(log, "closing the Playwright browser", e)
    # The helpers stop in the reverse of the order startup() started them (R-LIF-03). Each stop is on
    # its own, so one that fails is logged and the rest still stop.
    for name, stop in (
        ("face", face_live.stop_face),
        ("voice server", stop_voice),
        ("WhatsApp bridge", stop_bridge),
    ):
        try:
            await stop()
        except Exception as e:  # boundary: never leave the helpers after it running
            log.warning("Stopping the %s failed (%s)", name, type(e).__name__, exc_info=e)
    await missions.finish_imports()  # last: it can take minutes, and nothing else waits for it
