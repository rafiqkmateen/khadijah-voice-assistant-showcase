"""WhatsApp routes: the bridge posts incoming messages here, the page renames a contact, first-run pairing."""

import secrets

from fastapi import APIRouter, Request, Response
from fastapi.responses import RedirectResponse

from appstate import wa
from routes.schemas import WaIncoming, WaLanguage, WaRename
from routes.security import is_local, same_origin_local
from services import wa_leftovers
from services.briefing import send_test_briefing
from services.whatsapp import (
    NotSaved,
    handle_incoming,
    language_state,
    pair_url,
    rename_contact,
    set_contact_language,
)

router = APIRouter()


@router.post("/wa/incoming")
async def wa_incoming(request: Request):
    sent_token = request.headers.get("x-assistant-token", "")
    # An empty run secret matches nothing, so an empty or missing header never gets in.
    token_ok = bool(wa.token) and secrets.compare_digest(sent_token.encode(), wa.token.encode())
    if not is_local(request) or not token_ok:
        return Response(status_code=403)
    try:
        d = WaIncoming.model_validate(await request.json())
    except ValueError:  # not JSON, or not a JSON object (pydantic's ValidationError is a ValueError)
        return Response(status_code=400)
    chat_id = str(d.chatId or "")
    body = str(d.body or "")
    answer = await handle_incoming(
        chat_id,
        body,
        d.pushName,
        d.sender,
        audio=d.audio,
        audio_mime=str(d.audioMime or ""),
        audio_seconds=d.audioSeconds,
    )
    await wa_leftovers.tell()
    return answer


@router.post("/wa/briefing/test")
async def wa_briefing_test(request: Request):
    """Send the morning brief once, now, to the configured place (a check by hand; the 7 AM brief is unaffected)."""
    if not same_origin_local(request):
        return Response(status_code=403)
    return await send_test_briefing()


@router.post("/wa/rename")
async def wa_rename(request: Request):
    """Save the person's own name for a WhatsApp contact (settings.WA_CONTACTS), overriding their pushName
    from then on. A list of names that cannot be used is left as it is: {"ok": false, "error": the reason}."""
    if not same_origin_local(request):
        return Response(status_code=403)
    try:
        body = WaRename.model_validate(await request.json())
    except ValueError:  # not JSON, or not a JSON object (pydantic's ValidationError is a ValueError)
        return Response(status_code=400)
    try:
        label = rename_contact(str(body.chatId or ""), str(body.label or ""))
    except NotSaved as e:
        await wa_leftovers.tell()
        return {"ok": False, "error": str(e)}
    if label is None:
        return Response(status_code=400)
    return {"ok": True, "label": label}


@router.get("/wa/language")
async def wa_language(request: Request, chatId: str = ""):
    """The language replies to this chat go out in, for the card's header."""
    if not same_origin_local(request):
        return Response(status_code=403)
    await wa_leftovers.tell()
    return language_state(chatId)


@router.post("/wa/language")
async def wa_language_set(request: Request):
    """Set a contact's reply language by hand (the pencil on the card), or "Auto" to follow what they write. A list of
    languages that cannot be used is left as it is: {"ok": false, "error": the reason}."""
    if not same_origin_local(request):
        return Response(status_code=403)
    try:
        body = WaLanguage.model_validate(await request.json())
    except ValueError:  # not JSON, or not a JSON object (pydantic's ValidationError is a ValueError)
        return Response(status_code=400)
    try:
        state = set_contact_language(str(body.chatId or ""), body.language)
    except ValueError:  # no chat, or not a language name
        return Response(status_code=400)
    except NotSaved as e:
        await wa_leftovers.tell()
        return {"ok": False, "error": str(e)}
    return {"ok": True, **state}


@router.get("/wa/pair")
async def wa_pair(request: Request):
    """First-run pairing: sends this PC's own browser to the bridge's QR page, which needs the per-run token. The token
    is never printed or logged (the console is mirrored into the server log); only this redirect carries it,
    and only to a same-origin request from this PC (review row 9)."""
    if not same_origin_local(request):
        return Response(status_code=403)
    return RedirectResponse(pair_url())
