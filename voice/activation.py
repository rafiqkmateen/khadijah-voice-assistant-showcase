"""Accent-tolerant activation phrase detection and the heard-as log. The phrases follow the assistant's name, which
settings.load() sets at startup, so they are read as settings.NAME when a message arrives."""

import difflib
import os
import re

import settings
from settings import (
    ACTIVATION_LOG,
    ACTIVATION_LOG_MAX_LINES,
    ACTIVATION_MAX_WORDS,
    ACTIVATION_SIMILARITY,
)


def _norm(s):
    """Lowercase with all spaces and punctuation removed."""
    return re.sub(r"[\W_]+", "", s.lower())


def is_activation(text):
    """Accent-tolerant activation check. Only ever called on the user's own typed or spoken text."""
    words = text.split()
    norm = _norm(text)
    if not norm or len(words) > ACTIVATION_MAX_WORDS:
        return False
    phrases = [p for p in map(_norm, settings.ACTIVATION_PHRASES) if p]
    if any(p in norm for p in phrases):  # equals or contains a phrase
        return True
    if any(
        difflib.SequenceMatcher(None, _norm(w), "activate").ratio() >= ACTIVATION_SIMILARITY for w in words
    ):  # close variant of "activate"
        return True
    return any(
        difflib.SequenceMatcher(None, norm, p).ratio() >= ACTIVATION_SIMILARITY for p in phrases
    )  # whole message close to a phrase


def log_activation_heard(text):
    """Print the heard text and keep a de-duplicated, capped list of it in activation-heard.txt."""
    print(f"Activation heard as: {text}", flush=True)
    line = " ".join(text.split())
    if line.lower() == settings.CANONICAL_ACTIVATION.lower():
        return  # the page's automatic message, not something that was heard
    try:
        lines = []
        if os.path.exists(ACTIVATION_LOG):
            with open(ACTIVATION_LOG, "r", encoding="utf-8") as f:
                lines = f.read().splitlines()
        if line in lines:
            return
        lines = (lines + [line])[-ACTIVATION_LOG_MAX_LINES:]
        with open(ACTIVATION_LOG, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
    except OSError as e:
        print(f"Activation log write failed ({type(e).__name__}: {e})", flush=True)
