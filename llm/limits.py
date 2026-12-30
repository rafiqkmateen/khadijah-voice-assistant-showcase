"""The allowance figures a company sends back in the headers of a reply already being made.

llm/openai_style.py hands each reply's headers to note(); nothing here makes a call. Only
ChatGPT and Muse are kept, the two whose companies document x-ratelimit-remaining-requests and
-tokens. read(ai) gives the last figures with the time they were read, or None.
This file imports nothing from llm.
"""

import re
import time

KEPT = ("chatgpt", "muse")
_COUNT = re.compile(r"\d{1,12}\Z")
_RESET = re.compile(r"[0-9A-Za-z.:]{1,20}\Z")  # "6m0s", "1s", "120ms"

# ai id -> {"requests_left", "tokens_left", "reset_requests", "reset_tokens", "read_at"}
_seen = {}


def _header(headers, name):
    """Return one header as stripped text, or "" when it is missing or cannot be read."""
    try:
        value = headers.get(name)
    except Exception:  # noqa: BLE001  odd headers keep no figure
        return ""
    return value.strip() if isinstance(value, str) else ""


def _count(headers, name):
    text = _header(headers, name)
    return int(text) if _COUNT.match(text) else None


def _reset(headers, name):
    text = _header(headers, name)
    return text if _RESET.match(text) else ""


def note(ai, headers):
    """Keep the allowance figures of one reply's headers, for ChatGPT and Muse only."""
    if ai not in KEPT or headers is None:
        return
    requests_left = _count(headers, "x-ratelimit-remaining-requests")
    tokens_left = _count(headers, "x-ratelimit-remaining-tokens")
    if requests_left is None and tokens_left is None:
        return
    _seen[ai] = {
        "requests_left": requests_left,
        "tokens_left": tokens_left,
        "reset_requests": _reset(headers, "x-ratelimit-reset-requests"),
        "reset_tokens": _reset(headers, "x-ratelimit-reset-tokens"),
        "read_at": time.time(),
    }


def read(ai):
    """Return the last figures kept for ai (a copy), or None when none were given."""
    got = _seen.get(ai)
    return dict(got) if got else None
