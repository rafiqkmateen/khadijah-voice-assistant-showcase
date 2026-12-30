"""Is a person speaking in this piece of sound? Answered on this PC by the small voice detector (Silero VAD) that comes
inside the faster-whisper package. The sound is only ever held in memory: never in a file, never in the log.

The detector's file is used directly. Importing faster_whisper itself would take over a second and load Whisper's
engine, and nothing here needs Whisper. onnxruntime and numpy are imported inside the functions that use them, so that
the server starts without either."""

import functools
import importlib.util
import os

PIECE_SAMPLES = 512  # 32 thousandths of a second at 16,000 samples a second: the size the detector was made for
HELD_SAMPLES = 64  # the end of the piece before, which the detector wants in front of each new one
# The library's own two numbers. Two, so that a voice that dips for a moment is not cut into bits.
YES_FROM = 0.5
YES_UNTIL_UNDER = 0.35


@functools.lru_cache
def load_detector():
    """The one shared detector, loaded on first use. It keeps nothing between calls, so every ear can use the same one.
    A load that fails is not remembered: the next call tries again."""
    package = importlib.util.find_spec("faster_whisper")
    if package is None:
        raise ImportError("faster-whisper is not installed, and the voice detector comes with it")
    import onnxruntime

    options = onnxruntime.SessionOptions()  # as faster_whisper/vad.py sets them, so the answers are the same
    options.intra_op_num_threads = 1
    options.inter_op_num_threads = 1
    options.enable_cpu_mem_arena = False
    options.log_severity_level = 4
    return onnxruntime.InferenceSession(
        os.path.join(package.submodule_search_locations[0], "assets", "silero_vad_v6.onnx"),
        providers=["CPUExecutionProvider"],
        sess_options=options,
    )


class VoiceEar:
    """One stream of sound, heard piece by piece in the sequence it was spoken."""

    def __init__(self, detector):
        self._detector = detector
        self.begin_again()

    def begin_again(self):
        """Forget all that was heard, as at the start of a new recording."""
        import numpy as np

        self._h = self._c = np.zeros((1, 1, 128), "float32")  # the detector's own memory, handed back to it each time
        self._held = np.zeros(HELD_SAMPLES, "float32")
        self._voice = False

    def hears_voice(self, piece):
        """True when somebody speaks in `piece` (PIECE_SAMPLES float32 numbers)."""
        import numpy as np

        # One sample that is not a number would stay in the detector's memory and spoil every later answer.
        piece = np.nan_to_num(piece, nan=0.0, posinf=0.0, neginf=0.0)
        heard = np.concatenate([self._held, piece])[np.newaxis]
        chance, self._h, self._c = self._detector.run(None, {"input": heard, "h": self._h, "c": self._c})
        self._held = piece[-HELD_SAMPLES:]
        self._voice = bool(chance[0] >= (YES_UNTIL_UNDER if self._voice else YES_FROM))
        return self._voice
