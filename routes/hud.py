"""Cards that read the machine: Claude and Gemini usage, log tails and the HUD machine readout."""

from fastapi import APIRouter, Request, Response

import features
from routes.security import same_origin_local
from services import ai_usage
from services.claude_app import restart_offered
from services.gemini_usage import gemini_limit_flag_answer, gemini_usage_answer
from services.telemetry import machine_snapshot
from services.usage import assistant_log_answer, claude_limit_flag_answer, claude_usage_answer
from util.runtime import rt
from util.setup_kind import is_template

router = APIRouter()

SYSTEM_OFF = {"ok": False, "note": "The System Applications cards are switched off."}  # features.py: the system group is false
CLAUDE_OFF = {"ok": False, "note": "The Claude cards are switched off."}  # features.py: the claude group is false


@router.get("/api/khadijah-log")  # the page asks by the earlier app's name; the clean copy's name is /api/assistant-log
async def assistant_log(request: Request):
    if not same_origin_local(request):
        return Response(status_code=403)
    if not features.enabled("system"):
        return SYSTEM_OFF
    return await assistant_log_answer()


@router.get("/api/hud/machine")
async def hud_machine(request: Request):
    if not same_origin_local(request):
        return Response(status_code=403)
    return machine_snapshot()


@router.get("/api/claude-limit-flag")
async def claude_limit_flag(request: Request):
    """Which Claude plan limits are at 90% or more, from the saved snapshot only (never a scrape)."""
    if not same_origin_local(request):
        return Response(status_code=403)
    if not features.enabled("claude"):
        return {"ok": False, "hot": []}
    return await claude_limit_flag_answer()


@router.get("/api/claude-usage")
async def claude_usage(request: Request):
    """Full claude.ai usage snapshot, scraped live by claude_usage_scrape.py into claude-limits.json.
    The person's own API spend (usage_tracker, measured locally) is reported alongside it,
    separately. On a copy made by Setup a good answer also says whether the card offers
    Restart Claude."""
    if not same_origin_local(request):
        return Response(status_code=403)
    if not features.enabled("claude"):
        return CLAUDE_OFF
    answer = await claude_usage_answer()
    if is_template(features.saved_config()) and isinstance(answer, dict) and answer.get("ok"):
        return {**answer, "restart": restart_offered()}
    return answer


@router.get("/api/gemini-limit-flag")
async def gemini_limit_flag(request: Request):
    """Which Gemini plan limits are at 90% or more, from the saved numbers only (never a read)."""
    if not same_origin_local(request):
        return Response(status_code=403)
    if not features.enabled("claude"):  # the AI section's group (its id stays "claude")
        return {"ok": False, "hot": []}
    return await gemini_limit_flag_answer()


@router.get("/api/gemini-usage")
async def gemini_usage(request: Request):
    """The Gemini app's plan limits and her own Gemini calls.

    Google's page is read by gemini_usage_scrape.py when the card opens on old numbers.
    """
    if not same_origin_local(request):
        return Response(status_code=403)
    if not features.enabled("claude"):
        return CLAUDE_OFF
    return await gemini_usage_answer()


@router.get("/api/ai-usage/{ai}")
async def ai_usage_card(ai: str, request: Request):
    """Return the usage card of ChatGPT, Grok, DeepSeek or Muse (services/ai_usage.py)."""
    if not same_origin_local(request):
        return Response(status_code=403)
    if not features.enabled("claude"):
        return CLAUDE_OFF
    reply = await ai_usage.data(ai, rt.http_client)
    if reply is None:
        return Response(status_code=404)
    return reply
