"""Sends one reply line to the page: the text, whatever rides with it (the model badge, the effort), and its speech."""

from appstate import routing
from voice.tts import speak_progressively, voice_ready


async def send_reply(ws, reply_id, text, shown=None, **fields):
    """One `response` message (no model call), spoken when a voice is ready. `shown` is the on-screen text when it
    differs from `text`; extra fields (the model badge, the summary's model) ride along."""
    if fields.get("model"):
        routing["shown"] = fields["model"]  # what the badge will say, so a quiet spell can undo it
    fields = {"text": text if shown is None else shown, **fields}
    if text.strip() and voice_ready():
        await speak_progressively(text, ws, reply_id, fields)
        return
    await ws.send_json({"type": "response", "id": reply_id, **fields})
