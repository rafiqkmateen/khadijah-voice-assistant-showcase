"""Adobe Premiere Pro's one route: open the program (R-INS-17). Nothing else is offered for now."""

from fastapi import APIRouter, Request, Response

import features
from routes.security import same_origin_local
from services import premiere

router = APIRouter()

# features.node_on: not ticked, or an install Setup did not make; Premiere Pro is never touched
PREMIERE_OFF = {"ok": False, "note": "Adobe Premiere Pro is not switched on."}


@router.post("/api/premiere-pro/open")
async def premiere_open(request: Request):
    """Open Adobe Premiere Pro when its node is on; this computer's page only."""
    if not same_origin_local(request):
        return Response(status_code=403)
    if not features.node_enabled("premiere-pro"):
        return PREMIERE_OFF
    return await premiere.open_app()
