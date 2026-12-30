"""The small words under nodes and the lines under the menu entries (R-INS-90, step 19).

Each is cleaned as plain short text, checked from a sent choice set, put in the settings file
with what is saved kept, and read back for the page.
"""

import re

import first_run
import personal_path

from .choices_catalog import BACKDROP_TOOLS, NODE_WORD_MAX
from .choices_text import KEY_LOOKS


def node_word(value):
    """Return the small word under a node as plain short text ("" for none), R-INS-90."""
    if not isinstance(value, str):
        return ""
    value = re.sub("[\x00-\x1f\x7f\u200b-\u200f\u202a-\u202e\u2066-\u2069<>\"`&]", "",
                   value)
    value = " ".join(value.split())[:NODE_WORD_MAX].strip()
    return "" if KEY_LOOKS.match(value) else value  # a pasted key is never shown on a page


def check_node_words(raw, ticked, problems):
    """Return {node id: word} for the ticked nodes.

    "" is kept only for a truly empty box (it takes a saved word away); a word that cleans to
    nothing (a pasted key, or marks only) is left out, so the saved word stays.
    """
    if raw is None:
        return {}
    if not isinstance(raw, dict):
        problems.append("The small words must be a block of node and word.")
        return {}
    out = {}
    for key, value in raw.items():
        if key not in ticked or not isinstance(value, str):
            continue
        word = node_word(value)
        if word or not value.strip():
            out[key] = word
    return out


def apply_node_words(cfg, clean):
    """Put the sent words in cfg's "node_words"; an empty one takes its word away (R-INS-90).

    A node the page sent no word for keeps the word saved for it.
    """
    sent = clean.get("node_words") or {}
    if not sent:
        return
    saved = cfg.get("node_words") if isinstance(cfg.get("node_words"), dict) else {}
    words = dict(saved)
    for key, word in sent.items():
        if word:
            words[key] = word
        else:
            words.pop(key, None)
    if words:
        cfg["node_words"] = words
    else:
        cfg.pop("node_words", None)


def check_menu_places(raw, sections, tools, problems):
    """Return {menu entry: line} for the ticked sections and tools (step 19, notes item 7).

    The tools are the ticked Calendar, Tasks and WhatsApp. Home is not one: its line is its
    Backdrops name.

    Cleaned as a node's small word; "" is kept only for a truly empty box (it takes a saved line
    away); a line that cleans to nothing (a pasted key, or marks only) is left out.
    """
    if raw is None:
        return {}
    if not isinstance(raw, dict):
        problems.append("The lines under the menu entries must be a block of entry and line.")
        return {}
    offered = {s["id"] for s in sections} | {t for t in BACKDROP_TOOLS
                                             if (tools or {}).get(t) is True}
    out = {}
    for key, value in raw.items():
        if key not in offered or not isinstance(value, str):
            continue
        word = node_word(value)
        if word or not value.strip():
            out[key] = word
    return out


def apply_menu_places(cfg, clean):
    """Put the sent lines in cfg's "page_words" "menu_places" (the key the program reads).

    An empty one takes its line away. An entry the page sent no line for keeps its saved one,
    and the other "page_words" tables are left as they are.
    """
    sent = clean.get("menu_places") or {}
    if not sent:
        return
    words = cfg.get("page_words") if isinstance(cfg.get("page_words"), dict) else {}
    saved = words.get("menu_places") if isinstance(words.get("menu_places"), dict) else {}
    lines = dict(saved)
    for key, word in sent.items():
        if word:
            lines[key] = word
        else:
            lines.pop(key, None)
    words = dict(words)
    if lines:
        words["menu_places"] = lines
    else:
        words.pop("menu_places", None)
    cfg["page_words"] = words


def saved_menu_places(folder):
    """Return the saved {menu entry: line} block for the page, each line cleaned again."""
    try:
        cfg = first_run.load_json(personal_path.settings_path(folder), {})
    except (OSError, ValueError):
        return {}
    words = cfg.get("page_words") if isinstance(cfg, dict) else None
    raw = words.get("menu_places") if isinstance(words, dict) else None
    if not isinstance(raw, dict):
        return {}
    lines = {k: node_word(v) for k, v in raw.items() if isinstance(k, str)}
    return {k: v for k, v in lines.items() if v}


def saved_node_words(folder):
    """Return the saved {node id: word} block for the page, each word cleaned again."""
    try:
        cfg = first_run.load_json(personal_path.settings_path(folder), {})
    except (OSError, ValueError):
        return {}
    raw = cfg.get("node_words") if isinstance(cfg, dict) else None
    if not isinstance(raw, dict):
        return {}
    words = {k: node_word(v) for k, v in raw.items() if isinstance(k, str)}
    return {k: v for k, v in words.items() if v}
