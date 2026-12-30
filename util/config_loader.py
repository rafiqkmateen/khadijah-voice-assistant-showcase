"""The one place config.json is read (review finding 35). util/personal.py says where it is:
your folder's when config/personal.json names one, else data/config.json.

Anchored to this file's folder (never the current directory), read as utf-8-sig so a BOM from Notepad
cannot break it, and cached for the life of the process. Treat the returned dict as read-only.
Errors name the problem but never echo the file's contents.

Keys and tokens are not in config.json. They live in the Windows credential store, typed once, and this module fills
them into the returned dict under their usual names (SECRET_KEYS). A key written in the file is ignored, so a copy of
the file carries no secret (decision D4). A key that is not in the store reads as an empty text, "not set".

The project ships data/config.example.json (every key present, texts empty, lists empty, numbers null). A blank file
loads like any other: every reader treats an empty text, an empty list or null as "not set" (settings._text,
features.location, ...), never as an error.
"""

import json
import os
import threading
from functools import partial

import keyring
from keyring.errors import KeyringError

from util import list_pieces, personal, run_mode

# this file lives in util\, so go up one level to the project root; the settings file sits in its data folder
_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
try:  # your folder's when config\personal.json names one, else data\config.json
    CONFIG_PATH = personal.settings_path(_PROJECT_ROOT)
    _STORE, _SWITCH_PROBLEM = personal.key_store_name(_PROJECT_ROOT), None
except personal.PersonalError as exc:  # said when the settings are first read
    CONFIG_PATH, _STORE, _SWITCH_PROBLEM = "", personal.derived_store(_PROJECT_ROOT), exc

# the credential store's name for this app; each key is stored under its own name. Test mode
# prefixes it, so a test never reaches the real store
SERVICE_NAME = run_mode.key_service(_STORE)
SECRET_KEYS = (
    "anthropic_api_key",
    "gemini_api_key",
    "tavily_api_key",
    "elevenlabs_api_key",
    "openai_api_key",
    "copilot_api_key",
    "deepseek_api_key",
    "xai_api_key",
    "meta_api_key",
    "perplexity_api_key",
    "other_ai_api_key",
    "webull_app_key",
    "webull_app_secret",
    "highlightly_api_key",
)
# secrets that are lists in the settings: typed as one line (commas or spaces between), read back as a list.
# A long line of a list in PIECED_LISTS is saved in pieces of whole entries (util/list_pieces.py).
SECRET_LISTS = (
    "google_calendar_urls",
    "broker_keys",
)
PIECED_LISTS = ("google_calendar_urls",)
LIST_PIECES_MAX = list_pieces.PIECES_MAX

# secrets too long for one entry: the Windows store holds about 1280 characters in an entry, a Google key file about 2400
BIG_SECRETS = ("google_service_account",)
ENTRY_MAX = 1280  # the most one entry can hold

_lock = threading.Lock()
_cache = None


def _check_switch():
    """Stop before any key is read or saved while the personal switch cannot be followed."""
    if _SWITCH_PROBLEM:
        raise _SWITCH_PROBLEM


def store_big_secret(name, value):
    """Save a long secret in pieces, whole or not at all (util/list_pieces.py save_big)."""
    if name not in BIG_SECRETS:
        raise ValueError(f"{name} is not a secret the credential store holds in pieces")
    _check_switch()
    list_pieces.save_big(
        name,
        value,
        read=partial(keyring.get_password, SERVICE_NAME),
        write=partial(keyring.set_password, SERVICE_NAME),
        remove=partial(keyring.delete_password, SERVICE_NAME),
    )


def read_big_secret(name):
    """A long secret put back together, or an empty text when it is not there or any piece is missing."""
    count = _read_secret(name)
    if not count.isdigit():
        return ""
    pieces = [_read_secret(f"{name}.{number}") for number in range(1, int(count) + 1)]
    return "" if not all(pieces) else "".join(pieces)


def _list_pieces(value):
    """Split a long line into pieces of whole entries; ValueError when it cannot all be kept."""
    groups = list_pieces.split_entries(value.replace(",", " ").split())
    pieces = [", ".join(group) for group in groups] or [""]
    if len(pieces) > LIST_PIECES_MAX:
        raise ValueError("the line holds too many entries for the credential store")
    if max(map(len, pieces)) > ENTRY_MAX:
        raise ValueError("one entry in the line is too long for the credential store")
    return pieces


def store_secret(name, value):
    """Save one key in the credential store under its name (SECRET_KEYS and SECRET_LISTS only).

    A long line of a list in PIECED_LISTS is saved in pieces. A list is saved whole or not at all:
    one that does not fit is refused, and a store that refuses half-way gets its old line back."""
    if name not in SECRET_KEYS and name not in SECRET_LISTS:
        raise ValueError(f"{name} is not a key the credential store holds")
    _check_switch()
    if name not in SECRET_LISTS:
        keyring.set_password(SERVICE_NAME, name, value)
        return
    long = name in PIECED_LISTS and len(value) > list_pieces.PIECE_SIZE
    list_pieces.save_pieces(
        name,
        _list_pieces(value) if long else [value],
        read=partial(keyring.get_password, SERVICE_NAME),
        write=partial(keyring.set_password, SERVICE_NAME),
        remove=partial(keyring.delete_password, SERVICE_NAME),
    )


def read_list_secret(name):
    """A list secret's whole line: the first piece and every later one ("name.2" ...), in order."""
    pieces = [_read_secret(name)]
    for number in range(2, LIST_PIECES_MAX + 1):
        piece = _read_secret(f"{name}.{number}")
        if not piece:
            break
        pieces.append(piece)
    return ", ".join(p for p in pieces if p)


def _read_secret(name):
    """One key from the credential store, or an empty text when it is not there or the store cannot be read."""
    try:
        return keyring.get_password(SERVICE_NAME, name) or ""
    except KeyringError:
        return ""


def load_config():
    global _cache
    with _lock:
        if _cache is None:
            _check_switch()
            try:
                with open(CONFIG_PATH, "r", encoding="utf-8-sig") as f:
                    data = json.load(f)
            except FileNotFoundError:
                raise RuntimeError(
                    "config.json not found in the data folder - copy data\\config.example.json to data\\config.json"
                ) from None
            except ValueError as exc:
                raise RuntimeError(
                    f"config.json is not valid JSON ({exc.__class__.__name__} at line {getattr(exc, 'lineno', '?')})"
                ) from None
            if not isinstance(data, dict):
                raise RuntimeError("config.json must contain a JSON object")
            for name in SECRET_KEYS:
                data[name] = _read_secret(name).strip(" \t\"',")  # a key never starts or ends with a quote mark or comma
            for name in SECRET_LISTS:
                entries = (e.strip("\"'") for e in read_list_secret(name).replace(",", " ").split())
                data[name] = [e for e in entries if e]  # pasted with quote marks from a settings file: cleaned
            _cache = data
        return _cache
