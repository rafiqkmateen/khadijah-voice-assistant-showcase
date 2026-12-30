"""her voice, the OmniVoice way: a small local speech server that runs OmniVoice and speaks in the voice of one sample recording.

It is the second local engine beside F5-TTS (voice/personal_voice_server.py) and answers exactly the same two routes, so
services/personal_voice.py and voice/tts.py treat both alike. It runs in OmniVoice's own Python
(settings.OMNIVOICE_PYTHON, under voice\\omnivoice-voice in the project folder), never in the project's Python and never
in F5's, because the two need different PyTorch and transformers versions. Nothing in the project imports this file.

Routes, on 127.0.0.1 only, each refused unless the Host is loopback and the per-run token is in `x-assistant-token`:
    GET  /health  -> {"ok": true, "ready": true|false}   ready once the model is loaded and warmed up
    POST /speak   {"text": "..."} -> audio/wav, 24 kHz 16-bit mono; 503 while still loading

Settings come from environment variables the launcher sets: PERSONAL_VOICE_PORT, PERSONAL_VOICE_TOKEN,
PERSONAL_VOICE_SAMPLE (the sample .wav; the words spoken in it are the .txt of the same name beside it) and
PERSONAL_VOICE_SPEED (1.0 leaves OmniVoice's own pace; below 1 is slower).

No language is passed to OmniVoice: it works the language out from the text, so English, Spanish or any other
language it knows is spoken as written.
"""

import hmac
import io
import json
import os
import sys
import threading
import time
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import soundfile as sf
import torch

PORT = int(os.environ.get("PERSONAL_VOICE_PORT", "3102"))
TOKEN = os.environ.get("PERSONAL_VOICE_TOKEN", "")
SAMPLE = os.environ.get("PERSONAL_VOICE_SAMPLE", "")
SPEED = float(os.environ.get("PERSONAL_VOICE_SPEED", "1.0"))
MAX_TEXT_CHARS = 1000  # one spoken chunk is far shorter (voice/tts.py caps a chunk at 260 characters)
LOOPBACK_HOSTS = {f"127.0.0.1:{PORT}", f"localhost:{PORT}"}
WARMUP_TEXT = "Ready."
SAMPLE_RATE = 24000


def say(line):
    print(f"  [Voice] {line}", flush=True)


def release_cache():
    """Hands PyTorch's unused cached graphics memory back to the card. Setting up the voice sample briefly needs about 5 GB
    and PyTorch keeps it; the model and one reply need about 2.3 GB, so this leaves the rest free for a live face."""
    if torch.cuda.is_available():
        torch.cuda.empty_cache()


class Engine:
    """The loaded OmniVoice model. One synthesis at a time: the graphics card does one job at a time anyway."""

    def __init__(self):
        self.model = None
        self.prompt = None
        self.ref_text = ""
        self.ready = False
        self.failed = ""
        self.lock = threading.Lock()

    def load(self):
        try:
            if not os.path.isfile(SAMPLE):
                raise FileNotFoundError(f"voice sample not found: {SAMPLE}")
            words_file = os.path.splitext(SAMPLE)[0] + ".txt"
            if not os.path.isfile(words_file):
                raise FileNotFoundError(f"the words of the voice sample are missing: {words_file}")
            with open(words_file, "r", encoding="utf-8-sig") as f:
                self.ref_text = f.read().strip()
            if not self.ref_text:
                raise ValueError(f"the words file is empty: {words_file}")
            started = time.time()
            from omnivoice import OmniVoice

            device = "cuda:0" if torch.cuda.is_available() else "cpu"
            dtype = torch.float16 if torch.cuda.is_available() else torch.float32
            self.model = OmniVoice.from_pretrained("k2-fsa/OmniVoice", device_map=device, dtype=dtype)
            self.prompt = self.model.create_voice_clone_prompt(ref_audio=SAMPLE, ref_text=self.ref_text)
            release_cache()
            say(f"model loaded on {device} in {time.time() - started:.1f} s; warming up")
            self.speak(WARMUP_TEXT)
            self.ready = True
            say(f"ready in {time.time() - started:.1f} s (sample {os.path.basename(SAMPLE)}, speed {SPEED})")
        except Exception as e:  # anything at all: the server stays up and says why on /health and in the log
            self.failed = f"{type(e).__name__}: {e}"
            say(f"could not load: {self.failed}")
            traceback.print_exc()

    def speak(self, text):
        """WAV bytes for `text` in her voice."""
        extra = {} if SPEED == 1.0 else {"speed": SPEED}
        with self.lock:
            audio = self.model.generate(text=text, voice_clone_prompt=self.prompt, **extra)
            release_cache()
        buf = io.BytesIO()
        sf.write(buf, audio[0].squeeze(), SAMPLE_RATE, format="WAV", subtype="PCM_16")
        return buf.getvalue()


engine = Engine()


class Handler(BaseHTTPRequestHandler):
    server_version = "AssistantOmniVoice/1"

    def log_message(self, fmt, *args):  # no access line per chunk; voice/tts.py prints each chunk's status and size
        pass

    def _allowed(self):
        host_ok = (self.headers.get("Host") or "").lower() in LOOPBACK_HOSTS
        token_ok = bool(TOKEN) and hmac.compare_digest(self.headers.get("x-assistant-token", ""), TOKEN)
        if not (host_ok and token_ok):
            self._send(403, b"forbidden", "text/plain")
            return False
        return True

    def _send(self, status, body, ctype):
        try:
            self.send_response(status)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            say("the caller went away; the reply was not delivered")  # a cancelled reply: the server hung up while it was being made

    def _json(self, status, obj):
        self._send(status, json.dumps(obj).encode("utf-8"), "application/json")

    def do_GET(self):
        if not self._allowed():
            return
        if self.path == "/health":
            self._json(200, {"ok": not engine.failed, "ready": engine.ready, "note": engine.failed})
        else:
            self._json(404, {"ok": False})

    def do_POST(self):
        if not self._allowed():
            return
        if self.path != "/speak":
            self._json(404, {"ok": False})
            return
        if not engine.ready:
            self._json(503, {"ok": False, "note": engine.failed or "still loading"})
            return
        try:
            length = int(self.headers.get("Content-Length") or 0)
            body = json.loads(self.rfile.read(min(length, 64 * 1024)) or b"{}")
            text = str(body.get("text", "")).strip()[:MAX_TEXT_CHARS] if isinstance(body, dict) else ""
        except ValueError:
            self._json(400, {"ok": False, "note": "body is not JSON"})
            return
        if not text:
            self._json(400, {"ok": False, "note": "no text"})
            return
        try:
            audio = engine.speak(text)
        except Exception as e:  # a failed synthesis answers 500 and the server carries on
            say(f"synthesis failed: {type(e).__name__}: {e}")
            self._json(500, {"ok": False, "note": type(e).__name__})
            return
        self._send(200, audio, "audio/wav")


def main():
    if not TOKEN:
        say("no token given; refusing to start")
        sys.exit(2)
    server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    server.daemon_threads = True
    say(f"listening on 127.0.0.1:{PORT}; loading the voice model")
    threading.Thread(target=engine.load, name="voice-load", daemon=True).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
