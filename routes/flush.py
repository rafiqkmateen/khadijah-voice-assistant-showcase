"""Flush System Resources routes: list what would close, then close it on go. The work is services/flush.py; this
file only guards the request the way every local route is guarded (same origin) and checks the system group is on."""

import asyncio

from fastapi import APIRouter, Request, Response

import features
from routes.security import same_origin_local
from services import flush

router = APIRouter()

SYSTEM_OFF = {
    "ok": False,
    "note": "The System Applications cards are switched off.",
}  # features.py: system group false


@router.post("/api/flush/scan")
async def flush_scan(request: Request):
    """List what a run would close and the memory it would free. Closes nothing."""
    if not same_origin_local(request):
        return Response(status_code=403)
    if not features.enabled("system"):
        return SYSTEM_OFF
    result = await asyncio.to_thread(flush.scan_sync)
    if result["ok"]:
        result["line"] = flush.list_line(result)
    return result


@router.post("/api/flush/explain")
async def flush_explain(request: Request):
    """Ask the AI what one listed program is, by {"name": ...} and nothing else. Closes nothing."""
    if not same_origin_local(request):
        return Response(status_code=403)
    if not features.enabled("system"):
        return SYSTEM_OFF
    try:
        body = await request.json()
    except (ValueError, RecursionError):  # not JSON, or nested too deep to read
        return Response(status_code=400)
    return await flush.explain(body.get("name") if isinstance(body, dict) else None)


@router.post("/api/flush/run")
async def flush_run(request: Request):
    """Close what the last list showed, only with {"go": true} after a list. Waits for Windows' prompt."""
    if not same_origin_local(request):
        return Response(status_code=403)
    if not features.enabled("system"):
        return SYSTEM_OFF
    go = False
    raw = await request.body()
    if raw.strip():
        try:
            body = await request.json()
        except ValueError:
            return Response(status_code=400)
        go = isinstance(body, dict) and body.get("go") is True
    return await asyncio.to_thread(flush.run_sync, go)


@router.post("/api/flush/free")
async def flush_free(request: Request):
    """How much of the memory the last run freed has come back. Reads only."""
    if not same_origin_local(request):
        return Response(status_code=403)
    if not features.enabled("system"):
        return SYSTEM_OFF
    return await asyncio.to_thread(flush.free_check_sync)


@router.post("/api/flush/progress")
async def flush_progress(request: Request):
    """Where a run is now: the steps finished so far. Reads only; the card asks for it while a run goes."""
    if not same_origin_local(request):
        return Response(status_code=403)
    if not features.enabled("system"):
        return SYSTEM_OFF
    return await asyncio.to_thread(flush.progress_sync)
