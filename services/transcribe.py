"""Speech to text for WhatsApp voice notes, run locally with faster-whisper (CPU, int8). The audio only ever exists as
bytes in memory: it is handed to the model as an in-memory file, never written to disk and never logged. The model
files themselves are kept in settings.WHISPER_DIR (downloaded once, on first use).
Every function answers None when speech to text is unavailable (package or model missing, too slow, a clip the model
cannot read) so the caller can still deliver the message as a plain voice note."""

import asyncio
import base64
import binascii
import concurrent.futures
import io
import logging
import threading

import settings
from util.logutil import warn_once

log = logging.getLogger("assistant.transcribe")

TRANSCRIBE_TIMEOUT_SECONDS = 120  # a clip that takes longer is delivered as a plain voice note
INSTALL_HINT = "py -3.12 -m pip install faster-whisper"

# Language names for the codes the speech model reports. Only a name from here is ever saved as a contact's language
# (it is later used in the sentence "translate into <language>"); an unlisted code is shown on the card but not saved.
LANGUAGE_NAMES = {
    "ar": "Arabic", "bn": "Bengali", "de": "German", "el": "Greek", "es": "Spanish", "fa": "Persian", "fr": "French",
    "he": "Hebrew", "hi": "Hindi", "id": "Indonesian", "it": "Italian", "ja": "Japanese", "ko": "Korean",
    "nl": "Dutch", "pl": "Polish", "pt": "Portuguese", "ro": "Romanian", "ru": "Russian", "sv": "Swedish",
    "th": "Thai", "tr": "Turkish", "uk": "Ukrainian", "ur": "Urdu", "vi": "Vietnamese", "zh": "Chinese",
}  # fmt: skip

_model = None
# One worker for everything the model does: loading, decoding and the fallback pass run one at a time, a note that
# is still waiting when its time runs out is dropped before it starts, and no other part of the app shares this thread.
_executor = concurrent.futures.ThreadPoolExecutor(max_workers=1, thread_name_prefix="whisper")
_clip = threading.local()  # on the model's thread: given_up, set once nobody waits for the clip at work any longer
_model_lock = threading.Lock()  # one load at a time; a second voice note waits for it


def voice_enabled():
    """The wa_voice_transcribe switch in config.json (on when the key is missing)."""
    return bool(settings.config.get("wa_voice_transcribe", True))


def mic_enabled():
    """The mic_whisper switch in config.json (on when the key is missing): the microphone's clips go to Whisper."""
    return bool(settings.config.get("mic_whisper", True))


def decode_voice(audio, seconds):
    """The raw bytes of a voice note from its base64 text, or None when it is too long, too big or not valid base64."""
    if seconds > settings.WA_VOICE_MAX_SECONDS or len(audio) * 3 // 4 > settings.WA_VOICE_MAX_BYTES:
        return None
    try:
        data = base64.b64decode(audio, validate=True)
    except (binascii.Error, ValueError):
        return None
    return data if 0 < len(data) <= settings.WA_VOICE_MAX_BYTES else None


def _model_name():
    return str(settings.config.get("whisper_model") or "small")


def _get_model():
    """The one shared WhatsApp model, loaded on first use. Raises ImportError when faster-whisper is not installed."""
    global _model
    with _model_lock:
        if _model is None:
            from faster_whisper import WhisperModel  # imported here so the server starts without the package

            _model = WhisperModel(
                _model_name(), device="cpu", compute_type="int8", cpu_threads=0, download_root=settings.WHISPER_DIR
            )
        return _model


def _give_up_if_told():
    given_up = getattr(_clip, "given_up", None)
    if given_up is not None and given_up.is_set():
        raise TimeoutError("nobody waits for this clip any longer")


def _run(given_up, data, task, hint):
    _clip.given_up = given_up
    try:
        return run_model(data, task, hint)
    finally:
        _clip.given_up = None


def run_model(data, task, hint=None):
    """(text, language code) for one clip. Runs in a worker thread: loading and decoding block. `hint` is words the model
    should spell right (routes/stt.py mic_hint); it never changes which language is heard. A clip whose time ran out is left at its next
    sentence, so the clip behind it does not wait for the rest."""
    model = _get_model()
    _give_up_if_told()
    segments, info = model.transcribe(
        io.BytesIO(data),
        beam_size=5,
        vad_filter=True,
        condition_on_previous_text=False,
        task=task,
        initial_prompt=hint,
    )
    said = []
    for s in segments:  # the model works out one stretch of speech at a time, as it is asked for
        _give_up_if_told()
        said.append(s.text.strip())
    text = " ".join(said).strip()
    return text, str(info.language or "")


async def _transcribe(data, task, hint=None, timeout=TRANSCRIBE_TIMEOUT_SECONDS):
    given_up = threading.Event()
    try:
        future = asyncio.get_running_loop().run_in_executor(_executor, _run, given_up, data, task, hint)
        return await asyncio.wait_for(future, timeout)
    except ImportError as e:
        warn_once(log, f"Voice note transcription (not installed; run: {INSTALL_HINT})", e)
    except asyncio.TimeoutError as e:
        warn_once(log, "Voice note transcription (timed out)", e)
    except Exception as e:  # noqa: BLE001  the model and the audio decoder raise many kinds; none may drop the message
        warn_once(log, "Voice note transcription", e)
    finally:
        given_up.set()  # also when the one who asked went away
    return None


def shutdown():
    """Called when the server stops: voice notes still waiting for the model never start."""
    _executor.shutdown(wait=False, cancel_futures=True)


async def preload():
    """Load the model at start-up (downloading it the first time) so the first voice note does not wait for it.
    Never raises: when it cannot load, a voice note is simply delivered without a transcript."""
    if not (voice_enabled() or mic_enabled()):
        return
    try:
        await asyncio.get_running_loop().run_in_executor(_executor, _get_model)
    except ImportError as e:
        warn_once(log, f"Voice note transcription (not installed; run: {INSTALL_HINT})", e)
    except Exception as e:  # noqa: BLE001  a failed preload only costs the first transcript
        warn_once(log, "Voice note model preload", e)


async def transcribe(data, hint=None, timeout=TRANSCRIBE_TIMEOUT_SECONDS):
    """(text, language code such as "es") for the spoken words in `data`, or None when unavailable. The text can be
    empty: the model ran and heard no speech."""
    return await _transcribe(data, "transcribe", hint, timeout)


async def translate_to_english(data):
    """The English translation of the speech in `data` made by the model itself, or None when unavailable. The
    fallback for when the text translation of a transcript fails."""
    result = await _transcribe(data, "translate")
    return result[0] if result else None
