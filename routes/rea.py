"""Reverse Engineer routes: run a teardown from the card (not voice) and fetch the last result on reopen. The
actual read is services/rea.py; this file only validates the request and guards it the same way every other
debug-Chrome read in this project is guarded (same-origin, one run at a time, a minimum gap between runs).

Gated on the "reverse-engineer" node (features.node_enabled): with it off the card is never drawn,
but these routes are gated too in case the card URL is hit directly, as routes/missions.py is.
The spoken teardown goes by the whole "market_research" group (services/chat.py)."""

import asyncio
import time

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from appstate import rea_state
import features
from routes.schemas import ReaRun
from routes.security import same_origin_local
from services import chrome_debug
from services.notes import save_teardown
from services import rea_tool
from services.rea import teardown
import settings

router = APIRouter()

# features.py: the Reverse Engineer node is off
MARKET_RESEARCH_OFF = {"ok": False, "error": "Market Research is switched off."}


async def _body(request, model):
    raw = await request.body()
    if not raw.strip():
        return model()
    try:
        return model.model_validate(await request.json())
    except ValueError:
        return None


@router.get("/api/rea/last")
async def rea_last(request: Request):
    """The last teardown this session has run, for the card to show again on reopen without re-running it."""
    if not same_origin_local(request):
        return JSONResponse({"ok": False, "error": "Forbidden."}, status_code=403)
    if not features.node_enabled("reverse-engineer"):
        return MARKET_RESEARCH_OFF
    if not rea_state.last_result:
        return {"ok": True, "result": None}
    return {
        "ok": True,
        "result": rea_state.last_result,
        "url": rea_state.last_url,
        "cleaned": rea_state.last_cleaned,
    }


async def _program_read(target):
    """A program or app read with the real tool: same guards as a website read (one at a time, a gap between runs),
    but no Chrome is involved, and the program is never run."""
    rea_state.named_url = ""  # "run that again" never opens a page named before the program
    if rea_state.running:
        return {"ok": False, "note": "A read is already running."}
    if time.time() - rea_state.last_run < settings.REA_MIN_INTERVAL_SECONDS:
        return {"ok": False, "note": "Please wait a moment before the next one."}
    rea_state.running = True
    try:
        rea_state.last_run = time.time()
        result = await asyncio.to_thread(rea_tool.read_program, target)
    finally:
        rea_state.running = False
    if not result.get("ok"):
        return {"ok": False, "note": result.get("note") or "The read did not work."}
    return {"ok": True, "program": True, "result": result}


@router.post("/api/rea/run")
async def rea_run(request: Request):
    """Runs a teardown of body.url (scope: "full" or "stack") and returns the result. Guarded the same way the
    voice path is (services/rea_voice.py rea_by_voice): one run at a time, REA_MIN_INTERVAL_SECONDS apart."""
    if not same_origin_local(request):
        return JSONResponse({"ok": False, "error": "Forbidden."}, status_code=403)
    if not features.node_enabled("reverse-engineer"):
        return MARKET_RESEARCH_OFF
    body = await _body(request, ReaRun)
    if body is None:
        return JSONResponse({"ok": False, "error": "Bad request."}, status_code=400)
    typed = str(body.url or "").strip()
    if not typed:
        return JSONResponse({"ok": False, "error": "No target given."}, status_code=400)
    kind, url = rea_tool.typed_target(typed)
    if kind == "program":
        return await _program_read(url)
    if kind == "ask":
        rea_state.named_url = ""  # "run that again" never opens a page named before this
        return {"ok": False, "note": rea_tool.ASK_WHICH}
    rea_state.named_url = url  # what "run that again" opens, also when this read is refused or fails
    scope = str(body.scope or "full").strip().lower()
    scope = scope if scope in ("full", "stack") else "full"

    if rea_state.running:
        return {"ok": False, "note": "A teardown is already running."}
    now = time.time()
    if now - rea_state.last_run < settings.REA_MIN_INTERVAL_SECONDS:
        return {"ok": False, "note": "Please wait a moment before the next one."}

    rea_state.running = True
    try:
        with chrome_debug.in_use():
            await asyncio.to_thread(chrome_debug.wait_while_closing)
            status = await asyncio.to_thread(chrome_debug.ensure_running)
            if status not in ("running", "started"):
                return {"ok": False, "note": chrome_debug.why_not(status)}
            rea_state.last_run = time.time()
            result = await teardown(url, scope=scope)
    finally:
        rea_state.running = False

    if not result.get("ok"):
        return {"ok": False, "note": result.get("note") or "The teardown didn't work."}

    rea_state.last_url = result["url"]
    rea_state.last_cleaned = result.get("cleaned", False)
    rea_state.last_result = result
    try:
        save_teardown(result["url"], result["report_markdown"])
    except OSError as e:
        print(f"  Reverse Engineer save error: {e}", flush=True)
    return {"ok": True, "result": result}
