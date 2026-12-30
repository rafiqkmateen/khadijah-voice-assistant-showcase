"""The /ws/mic link: her page sends the microphone's sound in small pieces and is told, for each, whether somebody is
speaking (services/voice_ear.py). The sound is only ever held in memory: never in a file, never in the log.

A piece is 2,056 bytes, little-endian: its number (uint32), 1 when the detector must begin again before it, else 0
(uint32), then 512 samples (float32). The page is sent {"ready": true} once, then {"piece": number, "voice": true or
false} for each piece. Close codes: 4000 a newer page listens now; 4001 no detector on this PC; 1011 the detector failed
on a piece. A foreign page gets no close code: its link is refused before it opens, which it sees as an HTTP 403."""

import asyncio
import logging
import struct

from fastapi import APIRouter, WebSocket

from routes.security import ws_origin_allowed
from services.voice_ear import PIECE_SAMPLES, VoiceEar, load_detector
from util.errors import WS_GONE
from util.logutil import warn_once

log = logging.getLogger("assistant.mic_ear")
router = APIRouter()

HEAD = struct.Struct("<II")
FRAME_BYTES = HEAD.size + 4 * PIECE_SAMPLES

_listening = None  # the one page she listens to; its own slot, apart from the page slot of routes/ws.py


async def close_quietly(ws, code):
    """Close a link that may be gone already."""
    try:
        await ws.close(code=code)
    except WS_GONE:
        pass


async def answer_pieces(ws, ear):
    """Judge each piece as it comes, one after the other, until the page leaves or the detector fails."""
    import numpy as np  # not at the top: the server must start without it. The loaded detector has it in memory already

    while True:
        message = await ws.receive()
        if message["type"] == "websocket.disconnect":
            return
        frame = message.get("bytes")
        if frame is None or len(frame) != FRAME_BYTES:
            continue
        number, fresh = HEAD.unpack_from(frame)
        if fresh:
            ear.begin_again()
        try:
            voice = await asyncio.to_thread(ear.hears_voice, np.frombuffer(frame, "<f4", offset=HEAD.size))
        except Exception as e:  # noqa: BLE001  the detector raises many kinds; the page is told by the close code
            warn_once(log, "Voice detector, on a piece of sound", e)
            await close_quietly(ws, 1011)
            return
        await ws.send_json({"piece": number, "voice": voice})


@router.websocket("/ws/mic")
async def mic_link(ws: WebSocket):
    global _listening
    if not ws_origin_allowed(ws):  # any page open in the browser could connect otherwise (routes/security.py)
        await ws.close(code=1008)  # before accept(), so the web server answers 403 and the code goes nowhere
        return
    await ws.accept()
    old, _listening = _listening, ws  # claim the slot before any await, so that the newest page always wins
    try:
        if old:
            await close_quietly(old, 4000)
        try:
            detector = await asyncio.to_thread(load_detector)
        except Exception as e:  # noqa: BLE001  not installed, or a file that cannot be read: the page hears "none here"
            warn_once(log, "Voice detector, loading", e)
            await close_quietly(ws, 4001)
            return
        await ws.send_json({"ready": True})
        await answer_pieces(ws, VoiceEar(detector))
    except WS_GONE:  # the page left, or a newer one closed this link while it was still busy
        pass
    finally:
        if _listening is ws:  # a replaced page must not clear the newer one
            _listening = None
