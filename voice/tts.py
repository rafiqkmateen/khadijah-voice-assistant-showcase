"""Speech output: the voice engine, chunk planning (Guide 3.9) and progressive sending.

Two engines, picked by settings.VOICE_ENGINE. "omni" is her own voice, made on this PC by the local OmniVoice speech
server (services/personal_voice.py starts it); before a chunk goes to it, every word in settings.VOICE_SPEAK_AS is swapped for the
spelling that makes OmniVoice say it right, and the text on screen is not touched. "elevenlabs" is the ElevenLabs service: its key
comes from the Windows key store only (and, if set, the voice and model from config.json), both through config_loader; the key is
never printed and goes nowhere but the ElevenLabs request header, and with no key found the assistant stays silent and says why in the log, once.
The same VOICE_SPEAK_AS swaps are made before a chunk goes to ElevenLabs.
"""

import asyncio
import base64
import logging
import re

from fastapi import WebSocket
import httpx

from util.config_loader import load_config
from util.runtime import rt
from services import face_live, personal_voice
import features
import settings
from util.logutil import warn_once
from util.tool_ticks import tool_on

log = logging.getLogger("assistant")

ELEVEN_URL = "https://api.elevenlabs.io/v1/text-to-speech/{voice}"
ELEVEN_OUTPUT = "mp3_44100_128"  # the page decodes it as it does any audio
ELEVEN_DEFAULT_MODEL = "eleven_flash_v2_5"  # the fast one: speech starts sooner
VOICE_SPEED = 0.80  # every spoken reply runs at this share of normal speed (ElevenLabs allows 0.7 to 1.2)
ELEVEN_DEFAULT_VOICE = "21m00Tcm4TlvDq8ikWAM"  # ElevenLabs' stock "Rachel", used until config.json names a voice
TTS_TIMEOUT = httpx.Timeout(60.0, connect=5.0)

SPEECH_FIRST_MIN = 25  # the first chunk holds this many characters at least...
SPEECH_FIRST_MAX = 90  # ...and at most, so speech starts after one short synthesis
SPEECH_CHUNK_MAX = 260  # no later chunk is longer than this
SPEECH_RAMP = 2.0  # each later chunk is at most this many times the one before it
SPEECH_MIN_PIECE = 25  # a sentence is only cut at a clause when both halves are at least this long

_eleven = None  # (key, voice, model, agent, branch), read from config.json once
_voice_ready = False  # the agent's own voice has been looked up (or there is no agent to ask)


def _first(cfg, names, needles):
    """The first non-empty string in cfg under one of `names`, else under any key whose name contains all of `needles`."""
    for name in names:
        value = cfg.get(name)
        if isinstance(value, str) and value.strip():
            return value.strip()
    for name, value in cfg.items():
        lowered = name.lower()
        if all(n in lowered for n in needles) and isinstance(value, str) and value.strip():
            return value.strip()
    return ""


def eleven_settings():
    """(key, voice id, model id) for ElevenLabs. The key is "" when the key store has none. With an agent_id (and branch_id) and no
    voice of its own, the voice is the one the agent is set to speak with (looked up once, see agent_voice)."""
    global _eleven
    if _eleven is None:
        cfg = dict(load_config())
        key = str(cfg.get("elevenlabs_api_key") or "")  # the key store's, taken before the file's blocks are read
        for name, value in list(cfg.items()):  # a nested block such as "elevenlabs": {"voice_id": ..., "model": ...}
            if "eleven" in name.lower() and isinstance(value, dict):
                cfg.update({f"elevenlabs_{k}": v for k, v in value.items()})
        voice = _first(cfg, ("elevenlabs_voice_id", "elevenlabs_voice"), ("eleven", "voice")) or ELEVEN_DEFAULT_VOICE
        model = _first(cfg, ("elevenlabs_model_id", "elevenlabs_model"), ("eleven", "model")) or ELEVEN_DEFAULT_MODEL
        own_voice = _first(cfg, ("elevenlabs_voice_id", "elevenlabs_voice"), ("eleven", "voice"))
        agent = _first(cfg, ("agent_id", "elevenlabs_agent_id"), ("agent", "id"))
        branch = _first(cfg, ("branch_id", "elevenlabs_branch_id"), ("branch", "id"))
        _eleven = (key, voice, model, agent if not own_voice else "", branch)
        if not key:
            print("  Voice: no ElevenLabs key in the Windows key store -" + ("no backup for the own voice" if settings.VOICE_ENGINE == "omni" else "replies will be silent"), flush=True)
        else:
            print(f"  Voice: ElevenLabs ready (model {model})", flush=True)
    return _eleven[:3]


async def agent_voice():
    """Once: the voice the ElevenLabs agent (agent_id, branch_id in config.json) is set to speak with, which then replaces the stock
    voice. Any failure leaves the stock voice and says so in the log."""
    global _eleven, _voice_ready
    if _voice_ready:
        return
    _voice_ready = True
    key, voice, model, agent, branch = _eleven
    if not key or not agent:
        return
    try:
        params = {"branch_id": branch} if branch else None
        resp = await rt.http_client.get(
            f"https://api.elevenlabs.io/v1/convai/agents/{agent}", params=params, headers={"xi-api-key": key}, timeout=15
        )
        if resp.status_code != 200:
            print(f"  Voice: could not read the agent (status {resp.status_code}); using the stock voice", flush=True)
            return
        found = ((resp.json().get("conversation_config") or {}).get("tts") or {}).get("voice_id")
        if found:
            _eleven = (key, found, model, agent, branch)
            print("  Voice: using the voice set on the ElevenLabs agent", flush=True)
        else:
            print("  Voice: the agent names no voice; using the stock voice", flush=True)
    except (httpx.HTTPError, OSError, ValueError) as e:
        warn_once(log, "ElevenLabs agent lookup", e)
        print(f"  Voice: agent lookup failed ({type(e).__name__}); using the stock voice", flush=True)


_backup_said = False  # the ElevenLabs backup for the own voice is named in the log once per start


def _say_backup():
    """One plain line in the log, once per start, the first time the ElevenLabs backup speaks."""
    global _backup_said
    if not _backup_said:
        _backup_said = True
        print("  Voice: the own voice gave no sound, so the ElevenLabs backup is speaking (those words go to ElevenLabs)", flush=True)


def voice_ready() -> bool:
    if not tool_on("voice", features.saved_config()):
        return False  # Setup's Voice tick is off: replies are shown, not spoken
    if settings.VOICE_ENGINE == "omni":
        return True  # while her voice is still loading a chunk comes back empty and the log says so once
    return bool(eleven_settings()[0])


def speak_as(text: str) -> str:
    """The text with every word in settings.VOICE_SPEAK_AS swapped for the spelling the voice says right (whole words, any
    case). Both engines are given it, so a rule he adds changes the sound whichever voice speaks (R-VOI-07)."""
    for word, spoken in settings.VOICE_SPEAK_AS.items():
        text = re.sub(rf"\b{re.escape(word)}\b", spoken, text, flags=re.IGNORECASE)
    return text


async def tts_chunk(chunk: str) -> bytes:
    """Audio bytes for one short piece of text, or b"" on any failure. Cancelling the reply (Escape, a newer message)
    cancels the request at once."""
    if not tool_on("voice", features.saved_config()):
        return b""  # Setup's Voice tick is off (config tools_on): nothing is spoken; the saved voice stays
    if settings.VOICE_ENGINE == "omni":
        audio = await personal_voice.synthesize(speak_as(chunk))  # a cancelled reply raises here, before any backup
        if audio or not eleven_settings()[0] or await personal_voice.loading():
            return audio  # the own voice spoke, no backup key is saved, or it is still loading: nothing goes to ElevenLabs
        _say_backup()  # no sound from the own voice (failed, not installed, not ready in time): ElevenLabs speaks this piece
    key, voice, model = eleven_settings()
    if not key:
        return b""
    await agent_voice()
    key, voice, model = eleven_settings()
    try:
        async with rt.http_client.stream(
            "POST",
            ELEVEN_URL.format(voice=voice),
            params={"output_format": ELEVEN_OUTPUT},
            headers={"xi-api-key": key, "accept": "audio/mpeg"},
            json={"text": speak_as(chunk), "model_id": model, "voice_settings": {"speed": VOICE_SPEED}},
            timeout=TTS_TIMEOUT,
        ) as resp:
            body = await resp.aread()
            status = resp.status_code
        print(f"  TTS chunk status: {status}, size: {len(body)}", flush=True)
        if status == 200:
            return body  # mp3 bytes; the browser plays them
        print(f"  TTS error body: {body[:300].decode('utf-8', 'replace')}", flush=True)
    except (httpx.HTTPError, OSError) as e:
        warn_once(log, "TTS request", e)
        print(f"  TTS EXCEPTION: {type(e).__name__}: {e}", flush=True)
    return b""


_CLAUSE_END = re.compile(r"[,;:](?=\s)|\s[—–-]\s")


def _clause_cut(s: str, limit: float) -> int:
    """Index just after the last clause boundary (comma, semicolon, colon or dash) at or before `limit`, or -1 when no
    boundary leaves both the head and the tail at least SPEECH_MIN_PIECE long."""
    best = -1
    for m in _CLAUSE_END.finditer(s):
        end = m.start() if s[m.start()].isspace() else m.end()
        if end > limit:
            break
        if end >= SPEECH_MIN_PIECE and len(s) - end >= SPEECH_MIN_PIECE:
            best = end
    return best


def split_speech_chunks(text: str):
    """Speech chunks that never run dry (Guide 3.9). The first holds SPEECH_FIRST_MIN..SPEECH_FIRST_MAX characters so speech
    starts after one short synthesis and still covers the next chunk's; every later chunk is at most SPEECH_RAMP times the
    one before it, capped at SPEECH_CHUNK_MAX. A sentence that does not fit is cut at its last clause boundary that does;
    one with no usable boundary goes whole, and that is the one place a pause can still appear."""
    sentences = [s for s in re.split(r"(?<=[.!?])\s+", text.strip()) if s]
    chunks = []
    while sentences:
        first = not chunks
        cap = SPEECH_FIRST_MAX if first else min(SPEECH_CHUNK_MAX, SPEECH_RAMP * len(chunks[-1]))
        current = ""
        while sentences:
            s = sentences[0]
            room = cap - len(current) - (1 if current else 0)
            if len(s) <= room:
                current = f"{current} {s}".strip()
                sentences.pop(0)
                if first and len(current) >= SPEECH_FIRST_MIN:
                    break
                continue
            cut = _clause_cut(s, room) if room >= SPEECH_MIN_PIECE else -1
            if cut > 0:
                current = (current + " " + s[:cut].strip()).strip()
                sentences[0] = s[cut:].strip()
            elif not current:
                current = s  # a lone piece longer than the cap goes whole
                sentences.pop(0)
            break
        chunks.append(current)
    return chunks


async def speak_progressively(text: str, ws: WebSocket, reply_id, response_fields: dict):
    """Sends the 'response' message as soon as the first chunk is synthesized, then each later chunk as an
    audio-only message the page queues behind it. Every message but the last carries more=True, so the page can tell
    a pause between chunks from the end of the reply. Returns the total audio bytes sent."""
    chunks = split_speech_chunks(text) or [text]
    total = 0
    # Setup 1.0.16: while the own voice is still loading, the words show at once and the voice follows when it is
    # ready. Nothing goes to ElevenLabs in the meantime. A cancelled reply ends the wait.
    held = await personal_voice.loading()
    if held:
        await ws.send_json({"type": "response", "id": reply_id, **response_fields, "audio": "", "more": True})
        await personal_voice.wait_loaded()
    # Prefetch: chunk N+1 is already being synthesized while chunk N is encoded and sent.
    pending = asyncio.create_task(tts_chunk(chunks[0]))
    face = None  # her live face's frames for this reply (services/face_live.py): None when the page is to play the loop
    finished = False
    try:
        for i in range(len(chunks)):
            audio = await pending
            pending = asyncio.create_task(tts_chunk(chunks[i + 1])) if i + 1 < len(chunks) else None
            total += len(audio)
            if i == 0 and not held:
                face = face_live.begin_reply(ws, reply_id, audio)
            if face is not None and audio[:4] == b"RIFF":  # the face takes WAV only; a backup piece is MP3
                face.add_chunk(i, audio)  # its frames are made while the next chunk's voice is
            encoded = base64.b64encode(audio).decode("utf-8") if audio else ""
            if i == 0 and not held:
                await ws.send_json(
                    {
                        "type": "response",
                        "id": reply_id,
                        **response_fields,
                        "audio": encoded,
                        "more": len(chunks) > 1,
                        **({"face": True, "chunk": 0} if face is not None else {}),
                        **({"voice_unready": True} if not audio and personal_voice.unready() else {}),
                    }
                )
            elif encoded:
                await ws.send_json(
                    {"type": "audio", "id": reply_id, "audio": encoded, "more": i + 1 < len(chunks), **({"chunk": i} if face is not None else {})}
                )
        finished = True
    finally:
        if pending is not None and not pending.done():  # cancelled reply or a failed send: stop the next synthesis too
            pending.cancel()
        if face is not None:
            face.end() if finished else face.cancel()  # a finished reply lets the last chunk's frames go out; a cancelled one stops them
    return total
