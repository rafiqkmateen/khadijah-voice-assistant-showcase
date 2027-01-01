"""Restart Claude routes: ask, run on go, and read the state. The work is services/claude_restart.py; this file only
guards the request the way every other local route is guarded (same origin) and checks the feature is switched on."""

import asyncio

from fastapi import APIRouter, Request, Response

import features
from routes.security import same_origin_local
from services import claude_restart

router = APIRouter()

# features.py: the Claude Usage node, whose card holds the button, is off
CLAUDE_OFF = {"ok": False, "note": "The Claude cards are switched off."}


@router.post("/api/claude-restart")
async def claude_restart_post(request: Request):
    """No body, or {"go": false}: ask the question and close nothing. {"go": true}: run it if the question was asked."""
    if not same_origin_local(request):
        return Response(status_code=403)
    if not features.node_enabled("claude-usage"):
        return CLAUDE_OFF
    go = False
    raw = await request.body()
    if raw.strip():
        try:
            body = await request.json()
        except ValueError:
            return Response(status_code=400)
        go = isinstance(body, dict) and body.get("go") is True
    # A go checks the installed tool first, which takes a moment, so it runs beside the server's loop.
    return await asyncio.to_thread(claude_restart.confirm) if go else claude_restart.ask()


@router.get("/api/claude-restart/status")
async def claude_restart_status(request: Request):
    if not same_origin_local(request):
        return Response(status_code=403)
    if not features.node_enabled("claude-usage"):
        return CLAUDE_OFF
    return claude_restart.status()
