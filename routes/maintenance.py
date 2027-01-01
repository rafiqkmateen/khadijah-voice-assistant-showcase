"""Storage card (audit, cleaner) and master off switch."""

import asyncio
import threading

from fastapi import APIRouter, Request, Response
from fastapi.responses import JSONResponse

import features
from routes.schemas import CleanerClean
from routes.security import same_origin_local
from services import cleaner, cleaner_history, killswitch, maintenance, wa_bridge

router = APIRouter()

SYSTEM_OFF = {"ok": False, "note": "The System Applications cards are switched off."}  # features.py: the system group is false


@router.get("/maint/audit")
async def maint_audit(request: Request):
    if not same_origin_local(request):
        return Response(status_code=403)
    if not features.enabled("system"):
        return SYSTEM_OFF
    return await maintenance.audit_cached()


@router.post("/api/cleaner/scan")
async def cleaner_scan(request: Request):
    """The preview: measures and lists, deletes nothing."""
    if not same_origin_local(request):
        return Response(status_code=403)
    if not features.enabled("system"):
        return SYSTEM_OFF
    return await asyncio.to_thread(cleaner.scan_sync)


@router.post("/api/cleaner/clean")
async def cleaner_clean(request: Request):
    """Deletes the previewed items named by id. 409 when the preview is out of date."""
    if not same_origin_local(request):
        return Response(status_code=403)
    if not features.enabled("system"):
        return SYSTEM_OFF
    try:
        body = CleanerClean.model_validate(await request.json())
    except ValueError:  # not JSON, or not a JSON object (pydantic's ValidationError is a ValueError)
        return JSONResponse({"ok": False, "note": "Bad request."}, status_code=400)
    result = await asyncio.to_thread(cleaner.clean_sync, str(body.scan or ""), body.items)
    return JSONResponse(result, status_code=409 if result.get("stale") else 200)


@router.get("/api/cleaner/history")
async def cleaner_past_cleans(request: Request):
    """The record of past cleans, newest first. Only reads."""
    if not same_origin_local(request):
        return Response(status_code=403)
    if not features.enabled("system"):
        return SYSTEM_OFF
    return await asyncio.to_thread(cleaner_history.recent)


@router.post("/api/restart")
async def restart_channels(request: Request):
    """Stops everything exactly as /api/kill does, then starts it again after a short wait. 409 when the start script is missing."""
    if not same_origin_local(request):
        return Response(status_code=403)
    if not killswitch.start_script():
        note = "The file that starts the assistant was not found in its folder, so nothing was stopped."
        return JSONResponse({"ok": False, "note": note}, status_code=409)
    threading.Thread(target=killswitch.restart_channels, daemon=True).start()
    return {"ok": True}


@router.post("/api/bridge/pause")
async def pause_bridge(request: Request):
    """The backup's first step: closes the WhatsApp bridge and answers once it has ended (CL-079)."""
    if not same_origin_local(request):
        return Response(status_code=403)
    return await wa_bridge.pause_bridge()


@router.post("/api/bridge/resume")
async def resume_bridge(request: Request):
    """The backup's last step: starts the WhatsApp bridge again (CL-079)."""
    if not same_origin_local(request):
        return Response(status_code=403)
    return await asyncio.to_thread(wa_bridge.resume_bridge)


@router.post("/api/kill")
async def kill_channels(request: Request):
    if not same_origin_local(request):
        return Response(status_code=403)
    threading.Thread(target=killswitch.kill_channels, daemon=True).start()
    return {"ok": True}
