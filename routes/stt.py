"""Speech to text for the microphone: the page sends one recorded clip and Whisper (services/transcribe.py) answers with the
words and the language it heard, so the assistant can be spoken to in any language. The clip is held in memory only, never written to
disk and never logged."""

from fastapi import APIRouter, Request, Response
from fastapi.responses import JSONResponse

from routes.security import same_origin_local
import settings
from llm import openai_style
from services import transcribe

router = APIRouter()

MAX_CLIP_BYTES = 8 * 1024 * 1024  # a spoken sentence is a few hundred KB; this is room for a long one
MIC_TIMEOUT_SECONDS = 45  # shorter than the page's wait (CLIP_TIMEOUT_MS in speech-input.js), so the page always hears the answer


def mic_hint():
    """The words Whisper is to spell right: the assistant's name and the models' names, so they
    are not heard as other words. Names only, never a command word: Whisper can give its hint back
    on an unclear clip."""
    return ", ".join([settings.ASSISTANT_NAME, *(openai_style.shown_name(key) for key in settings.MODELS)])


@router.post("/api/stt")
async def api_stt(request: Request):
    if not same_origin_local(request):
        return Response(status_code=403)
    if not transcribe.mic_enabled():
        return JSONResponse({"ok": False, "note": "speech to text is switched off"}, status_code=503)
    try:
        declared = int(request.headers.get("content-length") or 0)
    except ValueError:
        declared = 0
    if declared > MAX_CLIP_BYTES:
        return JSONResponse({"ok": False, "note": "clip too long"}, status_code=413)
    data = await request.body()
    if not data:
        return JSONResponse({"ok": False, "note": "no audio"}, status_code=400)
    if len(data) > MAX_CLIP_BYTES:
        return JSONResponse({"ok": False, "note": "clip too long"}, status_code=413)
    result = await transcribe.transcribe(data, hint=mic_hint(), timeout=MIC_TIMEOUT_SECONDS)
    if result is None:
        return JSONResponse({"ok": False, "note": "speech to text is unavailable"}, status_code=503)
    text, language = result
    return {"ok": True, "text": text, "language": language}
