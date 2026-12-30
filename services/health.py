"""The health audit and the start-up ready signal (12-OCT-26). Feeds the disc's outer ring (GET /api/health) and the
staggered fade-in (GET /api/ready); routes/health.py serves both. The audit looks at the real parts, read-only, each with
a short timeout, off the event loop: the WhatsApp bridge, the debug Chrome and this server. A result is
reused for CACHE_SECONDS, and lifecycle.py keeps one fresh in the background."""

import asyncio
import importlib
import json
import logging
import os
import time
import urllib.request

import features
import settings
from appstate import wa
from llm.client import last_answer
from services.killswitch import last_saves
from services.peripherals import connected_batteries, low_batteries
from services import chrome_debug, personal_voice
from services.telemetry import machine_snapshot
from util.logutil import warn_once
from util.psutil_opt import psutil

log = logging.getLogger("assistant.health")

CACHE_SECONDS = 5
PROBE_TIMEOUT = 1.5  # a local port answers at once; a longer wait only slows the page's first ring
WA_STARTING_SECONDS = 45  # a bridge process this young is still starting, not broken

_BOOT = time.time()
_audit_lock = asyncio.Lock()
_cache = {"t": 0.0, "parts": None, "voice_ready": None}
_done = {"audit": False, "tasks": False, "calendar": False, "all": False}  # what has reported in; "all" never un-sets
_notes = {"tasks": "not loaded yet", "calendar": "not loaded yet"}
_wa_seen = {"t": 0.0}  # when the bridge process was first seen this run


def _part(pid, label, state, detail):
    return {"id": pid, "label": label, "state": state, "detail": detail}


def _probe_whatsapp():
    label = "WhatsApp bridge"
    if not settings.config.get("whatsapp_enabled"):
        return _part("whatsapp", label, "ok", "Turned off in settings.")
    proc = wa.proc
    alive = proc is not None and proc.poll() is None
    if not alive:
        _wa_seen["t"] = 0.0
    elif not _wa_seen["t"]:
        _wa_seen["t"] = time.time()
    req = urllib.request.Request(
        f"http://127.0.0.1:{settings.WA_SIDECAR_PORT}/health", headers={"x-assistant-token": wa.token}
    )
    try:
        with urllib.request.urlopen(req, timeout=PROBE_TIMEOUT) as r:
            body = json.loads(r.read(4096) or b"{}")
    except (OSError, ValueError):  # urllib's errors are OSErrors; a bridge that is simply off is normal: not logged
        if alive and time.time() - _wa_seen["t"] < WA_STARTING_SECONDS:
            return _part("whatsapp", label, "waiting", "The bridge is starting.")
        if alive:
            return _part("whatsapp", label, "down", "The bridge process is running but not answering.")
        return _part("whatsapp", label, "down", "The bridge is not running.")
    if isinstance(body, dict) and body.get("ready"):  # the bridge's /health says `ready` (bridge.mjs), never `connected`
        return _part("whatsapp", label, "ok", "Connected to WhatsApp.")
    if (wa.link_result or {}).get("state") == "pairing":  # the link process ran at start and needs his phone
        return _part("whatsapp", label, "waiting", "Scan the code on your phone.")
    return _part("whatsapp", label, "waiting", "The bridge is up and waiting for WhatsApp (pairing or reconnecting).")


def _probe_chrome():
    if chrome_debug.port_open(PROBE_TIMEOUT):
        if chrome_debug.taken():  # never where(): it may look for seconds
            return _part("chrome", "Debug Chrome", "down",
                         chrome_debug.why_not(chrome_debug.TAKEN))
        return _part("chrome", "Debug Chrome", "ok", f"Answering on port {chrome_debug.PORT}.")
    return _part("chrome", "Debug Chrome", "waiting", "Not running; it starts the first time a report or read needs it.")


def _probe_server():
    mins = int((time.time() - _BOOT) // 60)
    return _part("server", "Server", "ok", f"Answering on port {settings.SERVER_PORT}; up {mins} min.")


def _probe_voice():
    """True when her local speech server says it is ready, False when it is not, None when no local engine is her voice."""
    try:
        return personal_voice.probe_ready(PROBE_TIMEOUT)
    except Exception as e:  # boundary: a probe must never take the audit down
        warn_once(log, "health probe voice", e)
        return False


def _safe(fn, pid, label):
    """One probe, never raising: an unexpected fault becomes a 'down' row and is logged once."""
    try:
        return fn()
    except Exception as e:  # boundary: a probe must never take the audit (or the disc) down
        warn_once(log, f"health probe {pid}", e)
        return _part(pid, label, "down", f"The check failed ({type(e).__name__}).")


async def audit(force=False):
    """The parts list, reusing a result younger than CACHE_SECONDS. The first completed call is what makes `disc` ready."""
    if not force and _cache["parts"] and time.time() - _cache["t"] < CACHE_SECONDS:
        return _cache["parts"]
    async with _audit_lock:
        if not force and _cache["parts"] and time.time() - _cache["t"] < CACHE_SECONDS:
            return _cache["parts"]
        probes = [
            asyncio.to_thread(_safe, _probe_whatsapp, "whatsapp", "WhatsApp bridge"),
            asyncio.to_thread(_probe_voice),
        ]
        if features.debug_chrome_needed():
            probes.append(asyncio.to_thread(_safe, _probe_chrome, "chrome", "Debug Chrome"))
        whatsapp, voice_ready, *chrome = await asyncio.gather(*probes)
        parts = [_probe_server(), whatsapp, *chrome]
        _cache["t"], _cache["parts"], _cache["voice_ready"] = time.time(), parts, voice_ready
        _done["audit"] = True
        return parts


def overall(parts):
    """ok unless a part is down; down only when every part is (this server answering makes that unreachable in practice)."""
    states = [p["state"] for p in parts]
    if all(s == "down" for s in states):
        return "down"
    return "degraded" if "down" in states else "ok"


def active_model():
    """The model family that answered most recently: haiku, sonnet, opus, gemini or None before the first answer."""
    return last_answer["family"]


async def snapshot():
    parts = await audit()
    return {
        "ok": True,
        "parts": parts,
        "overall": overall(parts),
        "active_model": active_model(),
        "voice_ready": _cache["voice_ready"],
        "batteries": connected_batteries(),  # every connected Bluetooth device with a level
        "low_batteries": low_batteries(),
        "t": time.time(),
    }


async def health_loop():
    """Keeps the audit fresh so /api/health answers from the cache and `disc` becomes ready without anyone asking.
    Each round also tries once more what a refused save left in memory (row 149): here on the server's own loop, never
    in a thread, for the list of languages has no lock of its own."""
    while True:
        try:
            await audit()
        except Exception as e:  # boundary: the loop must outlive one bad round
            warn_once(log, "health loop", e)
        last_saves()  # nothing waiting: no file is touched
        await asyncio.sleep(CACHE_SECONDS * 3)


# ---------------------------------------------------------------- the ready signal
def mark_tasks_loaded(count):
    """Called by lifecycle.startup() once app.py's refresh_data() has read Tasks.md (it runs just before startup)."""
    _done["tasks"], _notes["tasks"] = True, f"{count} task(s) loaded"


async def warm_calendar():
    """Reads the calendar feeds once so the Tasks/Agenda panel has its data the moment it is asked for. Finishing counts as
    loaded even when a feed is down: the panel then shows what it has, which is what it would show anyway."""
    try:
        from services.calendar_agenda import (
            get_calendar_agenda,
        )  # inside the try: a missing icalendar must not stall the panels

        data = await asyncio.to_thread(get_calendar_agenda, 8)
        _notes["calendar"] = f"{len(data.get('events', []))} event(s) loaded"
    except Exception as e:  # boundary: a broken feed must not leave the panels waiting forever
        warn_once(log, "calendar warm-up", e)
        _notes["calendar"] = f"unavailable ({type(e).__name__})"
    _done["calendar"] = True


def _graph_ready():
    """The graph can be served: the page's node list file is there and the graph routes (broker nodes) are loaded."""
    nodes = os.path.isfile(
        os.path.join(settings.FRONTEND_DIR, "city", "home", "parts", "graph-nodes.js")
    )  # The City's shared scripts folder (moved there 2026-11-19)
    try:
        loaded = bool(importlib.import_module("routes.graph").NODE_ACCOUNT)
    except ImportError as e:
        warn_once(log, "graph routes check", e)
        loaded = False
    return nodes and loaded, "graph nodes and routes available" if nodes and loaded else "graph files not available"


def ready():
    """{"telemetry","disc","graph","panels","all","detail"}. `all` is latched: once every piece has reported, it stays true
    (a later sampler hiccup must not make the page, or its start-up refreshes, wait again)."""
    snap = machine_snapshot()
    if psutil is None:  # the sampler has said its last word: the readout shows "--" and nothing is left to wait for
        telemetry, tnote = True, "psutil is not installed; the readout shows --"
    else:
        telemetry = bool(snap.get("ok"))
        tnote = "machine sample ready" if telemetry else str(snap.get("note", "waiting for the first sample"))
    graph, gnote = _graph_ready()
    panels = _done["tasks"] and _done["calendar"]
    out = {"telemetry": telemetry, "disc": _done["audit"], "graph": graph, "panels": panels}
    _done["all"] = _done["all"] or all(out.values())
    out["all"] = _done["all"]
    out["detail"] = {
        "telemetry": tnote,
        "disc": "health audit completed" if _done["audit"] else "health audit has not completed yet",
        "graph": gnote,
        "panels": f"tasks: {_notes['tasks']}; calendar: {_notes['calendar']}",
    }
    return out
