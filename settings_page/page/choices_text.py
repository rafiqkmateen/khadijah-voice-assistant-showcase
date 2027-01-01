"""Plain words and keys: text cleaned for the page, text shaped like a key, the key names.

A key is never saved to a file or shown on the page: clean_text, plain_text and holds_key keep
anything shaped like one out of a name, a word or a progress file; check_keys says which keys a
save may store.
"""

import json
import re

import first_run

from .choices_catalog import (
    KEY_FILE_MAX,
    KEY_FILE_NAME,
    KEY_FILE_QUESTION,
    KEY_TEXT_MAX,
    WEBULL_KEYS,
)

# Anthropic, OpenAI and DeepSeek (sk-), Gemini (AIza), ElevenLabs (sk_), Tavily (tvly-), xAI
# (xai-) and Meta (LLM_<digits>_) key shapes: such text typed in a wrong box is never saved
KEY_LOOKS = re.compile(r"^(?:(sk-ant-|sk-|sk_|AIza|tvly-|xai-)[A-Za-z0-9_\-]{12,}"
                       r"|LLM_\d{6,}_\S{8,})")


def secret_names():
    """Every key name the store holds: first_run's secret questions, Webull's and the key file."""
    return set(first_run.SECRET_IDS) | set(WEBULL_KEYS) | {KEY_FILE_NAME, KEY_FILE_QUESTION}


def clean_text(value, limit):
    """Plain text: no hidden characters, single spaces; None when it is not text or too long."""
    if value is None:
        return ""
    if not isinstance(value, str):
        return None
    text = " ".join(first_run.no_hidden(value).split())
    return text if len(text) <= limit else None


def check_keys(keys, problems):
    """Return the keys to store {name: value}; a name not in the store's list is a problem."""
    if keys is None:
        return {}
    if not isinstance(keys, dict):
        problems.append("The keys could not be read.")
        return {}
    allowed, out = secret_names(), {}
    for name, value in keys.items():
        if name == KEY_FILE_QUESTION:
            name = KEY_FILE_NAME  # the page sends the key file's text under its question's id
        if name not in allowed:
            problems.append("A key was sent under a name Setup does not keep, so nothing was "
                            "saved.")
            continue
        if value is None or (isinstance(value, str) and not value.strip()):
            continue  # left empty: skipped
        limit = KEY_FILE_MAX if name == KEY_FILE_NAME else KEY_TEXT_MAX
        if not isinstance(value, str) or len(value) > limit:
            problems.append("One of the keys is too long or not text, so nothing was saved.")
            continue
        if name == KEY_FILE_NAME:
            try:
                info = json.loads(value)
            except ValueError:
                info = None
            if not isinstance(info, dict) or not info.get("client_email"):
                problems.append("The Google key file is not the one Google gives, so nothing "
                                "was saved.")
                continue
        out[name] = value.strip()
    return out


def holds_key(value):
    """Tell whether the choices carry a key: a key's name, or text shaped like a key."""
    if isinstance(value, dict):
        names = secret_names()
        return any(k in names or holds_key(v) for k, v in value.items())
    if isinstance(value, list):
        return any(holds_key(v) for v in value)
    return isinstance(value, str) and bool(KEY_LOOKS.match(value.strip()))


def short_words(value, limit, dropped=""):
    """Return a name or word as plain short text; "" for none, or when it is a pasted key.

    dropped: more characters to take out. The two joining marks (U+200C-D) stay between letters:
    emoji and some languages need them. The home page cleans alike (util/plain_text.py).
    """
    if not isinstance(value, str):
        return ""
    value = re.sub("[\x00-\x1f\x7f\u200b\u200e\u200f\u202a-\u202e\u2066-\u2069<>\"`"
                   + dropped + "]", "", value)
    value = " ".join(value.split())
    bare = value.replace("\u200c", "").replace("\u200d", "")
    if KEY_LOOKS.match(bare.strip()):  # a pasted key is never shown on a page
        return ""
    return value[:limit].strip(" \u200c\u200d")


def plain_text(value):
    """Return saved text the page may be shown, or None (not text, or shaped like a key)."""
    if not isinstance(value, str) or not value.strip() or KEY_LOOKS.match(value.strip()):
        return None
    return value.strip()
