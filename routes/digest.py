"""The daily Cartagena digest panel and the Great Debate stream."""

from fastapi.responses import JSONResponse, StreamingResponse
from fastapi import APIRouter, Request, Response

from routes.security import same_origin_local
import features
from routes.schemas import OracleDebate
from services.oracle import ORACLE_MAX_CHARS, debate_events, refused_events, take_run
from services.digest import build_digest

router = APIRouter()


@router.get("/digest/cartagena")
async def cartagena_digest(request: Request):
    # Builds the digest (outbound fetches, possibly a model call), so another website open in the browser must not be able to trigger it.
    if not same_origin_local(request):
        return Response(status_code=403)
    return await build_digest()


@router.post("/oracle/debate")
async def oracle_debate(request: Request):
    """Guarded before the body is parsed (Guide 18, rule 4), so the body is validated here, not as a parameter."""
    if not same_origin_local(request):
        return Response(status_code=403)
    if not features.node_enabled("great-debate"):
        return Response(status_code=404)
    try:
        body = OracleDebate.model_validate(await request.json())
    # not JSON, or not a JSON object (pydantic's ValidationError is a ValueError)
    except ValueError:
        return Response(status_code=400)
    strategy = str(body.text or "").strip()
    if not strategy:
        return Response(status_code=400)
    # R-DEB-01: a plan longer than ORACLE_MAX_CHARS is refused, never cut short, and the answer says why
    if len(strategy) > ORACLE_MAX_CHARS:
        return JSONResponse(
            {"error": f"The plan is longer than {ORACLE_MAX_CHARS:,} characters; shorten it."},
            status_code=400,
        )
    events = debate_events(strategy) if take_run() else refused_events()
    return StreamingResponse(events, media_type="application/x-ndjson")
