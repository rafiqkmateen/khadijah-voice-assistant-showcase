"""The DRS Companion route: start Companion by its Desktop shortcut."""

from fastapi import APIRouter, Request, Response

import features
from routes.security import same_origin_local
from services import companion

router = APIRouter()

# features.py: the DRS Companion node is off
VIDEO_OFF = {"ok": False, "note": "Drone is switched off."}


@router.post("/api/companion/open")
async def companion_open(request: Request):
    """Start DRS Companion; the page sends nothing, so no path comes from outside."""
    if not same_origin_local(request):
        return Response(status_code=403)
    if not features.node_enabled("drs-companion"):
        return VIDEO_OFF
    return await companion.open_app()
