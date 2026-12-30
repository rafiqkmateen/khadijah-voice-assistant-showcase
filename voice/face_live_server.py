"""Her live face: a small local server that moves her mouth to her real words and hands the page see-through frames.

It runs MuseTalk 1.5 (the mouth model) in its own Python (settings.FACE_LIVE_PYTHON, inside the MuseTalk folder), never in the
project's Python or her voice's: the three need different PyTorch and transformers versions. Nothing in the project imports this
file. Models and her prepared face load once at start, then every request is a short render.

Routes, on 127.0.0.1 only, each refused unless the Host is loopback and the per-run token is in `x-assistant-token`:
    GET  /health  -> {"ok": true, "ready": true|false, "note": "", "fps": <frames a second of the last renders or null>}
    POST /render?start=rest|next   body = one WAV (the voice server's chunk) -> a stream of frames, each as a 4-byte big-endian
                                   length then a WebP picture with a see-through background (504 by 672, the shape the page
                                   draws), ended by a length of 0. start=rest begins at her resting moment (the first chunk of a
                                   reply); start=next carries on where the last chunk ended. 503 while still loading.

The picture is made the way sources\\face\\make_face_webm.py makes the loop in use today: the same crop and size, her shirt recolored
to the panel's teal, the same cut-out and soft edge. The cut-out and the shirt's weights are worked out once per picture of her loop
and kept (look_cache.npz in the prepared-face folder), so a render only blends the mouth, recolors the shirt rows and encodes.

Settings come from environment variables the launcher sets: ASSISTANT_FACE_PORT, ASSISTANT_FACE_TOKEN, FACE_MUSETALK_DIR (the MuseTalk
folder: its models\\ and code), FACE_AVATAR_DIR (her prepared face: full_imgs, mask, coords.pkl, mask_coords.pkl, latents.pt),
FACE_MATTE (the black and white cut-out video of her loop), FACE_MAKE_WEBM (make_face_webm.py, for the look's constants),
FACE_REST_FRAME (the picture of her loop where her mouth is closed and her face is calm, 225 = second 9.0).
"""

import hmac
import io
import itertools
import json
import os
import pickle
import struct
import sys
import tempfile
import threading
import time
import traceback
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

PORT = int(os.environ.get("ASSISTANT_FACE_PORT", "3104"))
TOKEN = os.environ.get("ASSISTANT_FACE_TOKEN", "")
MUSETALK_DIR = os.environ.get("FACE_MUSETALK_DIR", "")
AVATAR_DIR = os.environ.get("FACE_AVATAR_DIR", "")
MATTE = os.environ.get("FACE_MATTE", "")
MAKE_WEBM = os.environ.get("FACE_MAKE_WEBM", "")
REST_FRAME = int(os.environ.get("FACE_REST_FRAME", "225"))
LOOPBACK_HOSTS = {f"127.0.0.1:{PORT}", f"localhost:{PORT}"}
FPS = 25
BATCH = 8  # pictures the mouth model makes at once
FIRST_BATCH = 4  # ... for the first few of a chunk, so the first picture is not waited for longer than it must be
MAX_RENDERS = 2  # chunks being made at once: the next one's start overlaps the end of this one, so its pictures are ready at the boundary
# The mouth model changes only the lower part of her face, and the VAE step that turns its answer into pixels is the biggest cost on the
# card. So only the latent rows from DECODE_FROM down (8 pixel rows each: from pixel row 64 of the 256-row face crop) are decoded, about
# half the work, and the rows above are her own picture. The difference in the part that is used is about one level in 255.
DECODE_FROM = 8
LOOK_VERSION = 1  # raise when the way the look is worked out below changes
SHIRT_START = 376  # the shirt's rows begin here in the 504 by 672 picture (its weights start at row 400 and are blurred a little upward)
MAX_BODY = 24 * 1024 * 1024
WEBP_QUALITY = 72  # the encoder's fast setting (method 0): about a fifth of the time of the slow one, and smaller files


def say(line):
    print(f"  [Face] {line}", flush=True)


def _read_bgr(path):
    import cv2

    return cv2.imread(path)


class Face:
    """The loaded mouth model, her prepared face and her cut-out look. One render at a time: the card does one job at a time."""

    def __init__(self):
        self.ready = False
        self.failed = ""
        self.order = threading.Lock()  # chunks take their place in her loop one at a time, in the order they arrive
        self.slots = threading.Semaphore(MAX_RENDERS)  # the next chunk can start while the last of the one before is still being made
        self.next_cycle = REST_FRAME
        self.tickets = itertools.count(1)  # one number per render request, in the order the requests came
        self.rest_ticket = 0  # the newest request that began a reply (a chunk 0) and took its place in the loop
        self.recent = deque(maxlen=5)  # frames a second of the last renders
        self.pool = ThreadPoolExecutor(max_workers=4)

    # ------------------------------------------------------------------ loading
    def load(self):
        try:
            started = time.time()
            for var, what in ((MUSETALK_DIR, "FACE_MUSETALK_DIR"), (AVATAR_DIR, "FACE_AVATAR_DIR"), (MATTE, "FACE_MATTE"), (MAKE_WEBM, "FACE_MAKE_WEBM")):
                if not var or not os.path.exists(var):
                    raise FileNotFoundError(f"{what} is not set or does not exist: {var!r}")
            os.chdir(MUSETALK_DIR)  # MuseTalk finds its models\ and configs from here
            sys.path.insert(0, MUSETALK_DIR)
            import numpy as np
            import torch

            self.np, self.torch = np, torch
            if not torch.cuda.is_available():
                raise RuntimeError("no NVIDIA graphics card is available to PyTorch")
            self.device = torch.device("cuda:0")
            self._safe_numpy_loading()

            from transformers import WhisperModel

            from musetalk.utils.audio_processor import AudioProcessor
            from musetalk.utils.utils import datagen, load_all_model

            self.datagen = datagen
            self.vae, self.unet, self.pe = load_all_model(
                unet_model_path=os.path.join("models", "musetalkV15", "unet.pth"),
                vae_type="sd-vae",
                unet_config=os.path.join("models", "musetalkV15", "musetalk.json"),
                device=self.device,
            )
            self.timesteps = torch.tensor([0], device=self.device)
            self.pe = self.pe.half().to(self.device)
            self.vae.vae = self.vae.vae.half().to(self.device)
            self.unet.model = self.unet.model.half().to(self.device)
            self.weight_dtype = self.unet.model.dtype
            self.audio_processor = AudioProcessor(feature_extractor_path=os.path.join("models", "whisper"))
            self.whisper = WhisperModel.from_pretrained(os.path.join("models", "whisper")).to(device=self.device, dtype=self.weight_dtype).eval()
            self.whisper.requires_grad_(False)
            say(f"models loaded in {time.time() - started:.1f} s")

            self._load_avatar()
            self._load_look()
            self._warm_up()
            self.ready = True
            say(f"ready in {time.time() - started:.1f} s ({len(self.latents)} pictures in her loop cycle)")
        except Exception as e:  # anything at all: the server stays up and says why on /health and in the log
            self.failed = f"{type(e).__name__}: {e}"
            say(f"could not load: {self.failed}")
            traceback.print_exc()

    def _safe_numpy_loading(self):
        """PyTorch 2.6+ loads checkpoints in its safe mode. MuseTalk's own checkpoints hold nothing but tensors, so this stays on and
        only allows numpy's plain data types (the DWPose file needs them; harmless here)."""
        np, torch = self.np, self.torch
        allowed = [np.ndarray, np.dtype] + [getattr(np.dtypes, n) for n in dir(np.dtypes) if n.endswith("DType")]
        allowed.append((np._core.multiarray._reconstruct, "numpy.core.multiarray._reconstruct"))
        allowed.append((np._core.multiarray.scalar, "numpy.core.multiarray.scalar"))
        torch.serialization.add_safe_globals(allowed)

    def _load_avatar(self):
        torch = self.torch
        base = AVATAR_DIR
        self.latents = torch.load(os.path.join(base, "latents.pt"))
        with open(os.path.join(base, "coords.pkl"), "rb") as f:
            self.coords = pickle.load(f)
        with open(os.path.join(base, "mask_coords.pkl"), "rb") as f:
            self.mask_coords = pickle.load(f)
        order = lambda folder: sorted(  # noqa: E731
            (n for n in os.listdir(folder) if n.lower().endswith(".png")), key=lambda n: int(os.path.splitext(n)[0])
        )
        full, masks = os.path.join(base, "full_imgs"), os.path.join(base, "mask")
        self.frames = [_read_bgr(os.path.join(full, n)) for n in order(full)]
        self.masks = [_read_bgr(os.path.join(masks, n)) for n in order(masks)]
        count = len(self.latents)
        if not (len(self.coords) == len(self.mask_coords) == len(self.frames) == len(self.masks) == count) or count % 2:
            raise ValueError("her prepared face is not complete (pictures, masks, coordinates and latents differ in number)")
        self.unique = count // 2  # her loop is played forward, then backward
        if not 0 <= REST_FRAME < self.unique:
            raise ValueError(f"FACE_REST_FRAME {REST_FRAME} is outside her loop of {self.unique} pictures")
        import cv2

        # her own face crop for each picture, at the size the mouth model works at: it fills the rows that are not decoded
        self.crops = [cv2.resize(f[y1:y2, x1:x2], (256, 256), interpolation=cv2.INTER_LANCZOS4) for f, (x1, y1, x2, y2) in zip(self.frames, self.coords)]

    def _load_look(self):
        """Her cut-out (alpha) and the shirt's recolor weights, for each picture of her loop, from the cache or worked out once."""
        np = self.np
        cache = os.path.join(AVATAR_DIR, "look_cache.npz")
        import importlib.util

        spec = importlib.util.spec_from_file_location("make_face_webm", MAKE_WEBM)
        mfw = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mfw)  # its constants: the size, the soft edge, the shirt's color
        self.mfw = mfw
        self.W, self.H = mfw.W, mfw.H
        self.teal = np.asarray(mfw.TEAL, dtype=np.float32)
        # What the look was worked out from: her loop, her cut-out, the look's own script and this file's thresholds (a change in any redoes it).
        key = np.array(
            [self.unique, self.W, self.H, SHIRT_START, LOOK_VERSION]
            + [os.path.getmtime(p) // 1 for p in (MATTE, MAKE_WEBM, os.path.join(AVATAR_DIR, "latents.pt"))]
        )
        if os.path.isfile(cache):
            try:
                with np.load(cache) as z:
                    if z["key"].shape == key.shape and np.array_equal(z["key"], key):
                        self.alpha, self.weight = z["alpha"], z["weight"]
                        say("her look loaded from its cache")
                        return
            except Exception as e:  # a half-written or damaged cache: work the look out again instead of failing every start
                say(f"her look cache could not be read ({type(e).__name__}); working it out again")
        say("working out her cut-out and shirt weights (once; kept for next time) ...")
        started = time.time()
        import matplotlib.colors as mc
        from PIL import Image, ImageFilter

        matte_frames = self._matte_frames()
        if len(matte_frames) != self.unique:
            raise ValueError(f"her cut-out video has {len(matte_frames)} pictures but her loop has {self.unique}")
        alpha = np.zeros((self.unique, self.H, self.W), dtype=np.uint8)
        weight = np.zeros((self.unique, self.H - SHIRT_START, self.W), dtype=np.uint8)
        for u in range(self.unique):
            small = self._crop(self.frames[u])  # BGR, the page's shape
            rgb = small[:, :, ::-1].astype(np.float64) / 255
            hsv = mc.rgb_to_hsv(rgb)
            hue, sat = hsv[..., 0] * 360, hsv[..., 1]
            warm = ((hue < 55) | (hue > 340)) & (sat > 0.28)
            w = mfw.SHIRT_ROWS * (~warm)
            w = np.array(Image.fromarray((w * 255).astype("uint8")).filter(ImageFilter.GaussianBlur(4))).astype(np.float64) / 255
            weight[u] = (w[SHIRT_START:] * 255 + 0.5).astype(np.uint8)
            matte = matte_frames[u].astype(np.float64) / 255
            soft = np.array(Image.fromarray((matte * 255).astype("uint8")).filter(ImageFilter.GaussianBlur(2.2))).astype(np.float64) / 255
            alpha[u] = (soft * mfw.FEATHER * 255 + 0.5).astype(np.uint8)
        partial = os.path.join(AVATAR_DIR, "look_cache.partial.npz")
        np.savez(partial, key=key, alpha=alpha, weight=weight)
        os.replace(partial, cache)  # whole or not at all
        self.alpha, self.weight = alpha, weight
        say(f"her look worked out in {time.time() - started:.1f} s")

    def _matte_frames(self):
        import cv2

        cap = cv2.VideoCapture(MATTE)
        out = []
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            out.append(self._crop(frame if frame.ndim == 2 else frame[:, :, 0]))
        cap.release()
        return out

    def _crop(self, image):
        """Her loop's picture (720 by 1280) cut to the page's three-by-four shape and scaled to 504 by 672, as make_face_webm.py does."""
        import cv2

        return cv2.resize(image[150:1110, 0:720], (self.W, self.H), interpolation=cv2.INTER_AREA)

    def _warm_up(self):
        np = self.np
        started = time.time()
        silence = np.zeros(FPS * 16000 // FPS, dtype="float32")  # one second of silence
        import soundfile as sf

        path = os.path.join(tempfile.gettempdir(), f"face_warmup_{os.getpid()}.wav")
        sf.write(path, silence, 16000)
        try:
            n = sum(1 for _ in self._render(path, rest=True))
        finally:
            os.remove(path)
        self.torch.cuda.empty_cache()
        self.next_cycle = REST_FRAME
        say(f"warm-up of {n} pictures took {time.time() - started:.1f} s")

    # ------------------------------------------------------------------ rendering
    def render(self, wav_bytes, rest):
        """Frames (WebP bytes) for one WAV, in order, as they are ready. At most MAX_RENDERS run at once."""
        ticket = next(self.tickets)
        with self.slots:
            path = os.path.join(tempfile.gettempdir(), f"face_chunk_{os.getpid()}_{threading.get_ident()}.wav")
            with open(path, "wb") as f:
                f.write(wav_bytes)
            started, frames = time.time(), 0
            try:
                for webp in self._render(path, rest, ticket):
                    frames += 1
                    yield webp
            finally:
                try:
                    os.remove(path)
                except OSError:
                    pass
                took = time.time() - started
                if frames >= FPS // 2 and took > 0:
                    self.recent.append(frames / took)

    def _render(self, wav_path, rest, ticket=0):
        torch = self.torch
        features, length = self.audio_processor.get_audio_feature(wav_path, weight_dtype=self.weight_dtype)
        if not features or length < 16000 // FPS:
            return
        with torch.no_grad():
            chunks = self.audio_processor.get_whisper_chunk(features, self.device, self.weight_dtype, self.whisper, length, fps=FPS)
            total = len(chunks)
            cycle = len(self.latents)
            with self.order:  # her place in the loop is taken now, so a chunk begun before this one ends carries on after it
                if ticket < self.rest_ticket:
                    return  # asked for before a newer reply began: its caller was cancelled, and it must not move the new reply's place
                if rest:
                    self.rest_ticket = ticket
                start = REST_FRAME if rest else self.next_cycle
                self.next_cycle = (start + total) % cycle
            gen = itertools.chain(
                self.datagen(chunks[:FIRST_BATCH], self.latents, FIRST_BATCH, delay_frame=start, device=self.device),
                self.datagen(chunks[FIRST_BATCH:], self.latents, BATCH, delay_frame=start + FIRST_BATCH, device=self.device),
            )
            pending = deque()
            index = 0
            for whisper_batch, latent_batch in gen:
                feats = self.pe(whisper_batch.to(self.device))
                latent_batch = latent_batch.to(device=self.device, dtype=self.unet.model.dtype)
                pred = self.unet.model(latent_batch, self.timesteps, encoder_hidden_states=feats).sample
                pred = pred.to(device=self.device, dtype=self.vae.vae.dtype)
                for res in self._decode_lower(pred):
                    pending.append(self.pool.submit(self._finish, res, (start + index) % cycle))
                    index += 1
                while pending and pending[0].done():
                    yield pending.popleft().result()
            while pending:
                yield pending.popleft().result()

    def _decode_lower(self, pred):
        """The mouth model's answer as pixels, for the latent rows from DECODE_FROM down only (BGR, 8 rows of pixels per latent row)."""
        vae = self.vae
        latents = (1 / vae.scaling_factor) * pred[:, :, DECODE_FROM:, :]
        image = vae.vae.decode(latents.to(vae.vae.dtype)).sample
        image = (image / 2 + 0.5).clamp(0, 1).detach().cpu().permute(0, 2, 3, 1).float().numpy()
        return (image * 255).round().astype("uint8")[..., ::-1]

    def _finish(self, res, c):
        """One picture: the mouth blended into her frame, cut to the page's shape, the shirt recolored, the cut-out added, encoded."""
        import cv2
        from PIL import Image

        from musetalk.utils.blending import get_image_blending

        np = self.np
        x1, y1, x2, y2 = self.coords[c]
        whole = self.crops[c].copy()  # her own face crop, with the decoded lower rows laid over it
        whole[DECODE_FROM * 8 :] = res
        mouth = cv2.resize(whole, (x2 - x1, y2 - y1))
        combined = get_image_blending(self.frames[c], mouth, self.coords[c], self.masks[c], self.mask_coords[c])
        small = self._crop(combined)
        rgb = small[:, :, ::-1].copy()
        u = c if c < self.unique else 2 * self.unique - 1 - c
        lower = rgb[SHIRT_START:].astype(np.float32) / 255.0
        w = self.weight[u].astype(np.float32)[..., None] / 255.0
        light = 0.3 * lower[..., 0] + 0.59 * lower[..., 1] + 0.11 * lower[..., 2]
        tinted = np.clip(self.teal[None, None, :] * (0.30 + 0.95 * light[..., None]), 0, 1)
        rgb[SHIRT_START:] = ((lower * (1 - w) + tinted * w) * 255 + 0.5).astype(np.uint8)
        rgba = np.dstack([rgb, self.alpha[u]])
        buf = io.BytesIO()
        Image.fromarray(rgba).save(buf, "WEBP", quality=WEBP_QUALITY, method=0, alpha_quality=70)
        return buf.getvalue()

    def fps(self):
        return round(sum(self.recent) / len(self.recent), 1) if self.recent else None


face = Face()


class Handler(BaseHTTPRequestHandler):
    server_version = "AssistantFace/1"

    def log_message(self, fmt, *args):  # no access line per chunk
        pass

    def _allowed(self):
        host_ok = (self.headers.get("Host") or "").lower() in LOOPBACK_HOSTS
        token_ok = bool(TOKEN) and hmac.compare_digest(self.headers.get("x-assistant-token", ""), TOKEN)
        if not (host_ok and token_ok):
            self._send(403, b"forbidden", "text/plain")
            return False
        return True

    def _send(self, status, body, ctype):
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, status, obj):
        self._send(status, json.dumps(obj).encode("utf-8"), "application/json")

    def do_GET(self):
        if not self._allowed():
            return
        if urlparse(self.path).path == "/health":
            self._json(200, {"ok": not face.failed, "ready": face.ready, "note": face.failed, "fps": face.fps()})
        else:
            self._json(404, {"ok": False})

    def do_POST(self):
        if not self._allowed():
            return
        url = urlparse(self.path)
        if url.path != "/render":
            self._json(404, {"ok": False})
            return
        if not face.ready:
            self._json(503, {"ok": False, "note": face.failed or "still loading"})
            return
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = 0
        if not 44 < length <= MAX_BODY:
            self._json(400, {"ok": False, "note": "body is not a usable WAV"})
            return
        wav = self.rfile.read(length)
        rest = parse_qs(url.query).get("start", ["rest"])[0] != "next"
        self.send_response(200)
        self.send_header("Content-Type", "application/octet-stream")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()  # no length: HTTP/1.0 style, the stream ends when the connection closes
        frames = face.render(wav, rest)
        try:
            for webp in frames:
                self.wfile.write(struct.pack(">I", len(webp)) + webp)
                self.wfile.flush()
            self.wfile.write(struct.pack(">I", 0))
            self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            say("the caller went away; render stopped")  # a cancelled reply
        except Exception as e:
            say(f"render failed: {type(e).__name__}: {e}")
            traceback.print_exc()
        finally:
            frames.close()  # lets go of the render lock at once, however this ended


def main():
    if not TOKEN:
        say("no token given; refusing to start")
        sys.exit(2)
    server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    server.daemon_threads = True
    say(f"listening on 127.0.0.1:{PORT}; loading her face")
    threading.Thread(target=face.load, name="face-load", daemon=True).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
