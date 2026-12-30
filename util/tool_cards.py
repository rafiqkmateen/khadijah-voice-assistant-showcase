"""Cards from your own tools folder: data only, never script.

A listed, usable tool (util/personal.py) may hold tools\\<name>\\cards.json:
{"cards": [{"id", "label", "section", "type", ...}, ...]}. Each card is checked and its text
cleaned here; a bad card is skipped with a warning naming the tool and the card, and the rest
load. The page adds the cards (frontend/city/home/own-cards.js); a card's "account" stays on the
server, where the report route reads it. Nothing here raises, and no warning names a full path.
"""

import json
import logging
import re

from market import card_runs
from util import personal

CARDS_FILE = "cards.json"
CARD_TYPES = frozenset({"broker", "claudereset"})
# A card may name any lower-case word as its account (card_runs.NAME); it runs only if the
# program has it built in (card_runs.BUILT_IN) or a tool added it: without that a card naming
# the account is not on the page and its
# report route starts nothing.
LOGO_ROUTE = "/city/own-card-logo/"
DEFAULT_COLOR = "#888888"
DEFAULT_VAL = 6
VAL_RANGE = (1, 12)
LABEL_MAX, EXCERPT_MAX, WAIT_MAX, BADGE_MAX = 60, 300, 120, 20
_ID = re.compile(r"[a-z0-9][a-z0-9-]{0,59}\Z")
_SECTION = re.compile(r"[a-z][a-z0-9_-]{0,39}\Z")
_COLOR = re.compile(r"#[0-9A-Fa-f]{6}\Z")
_LOGO = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,99}\.png\Z", re.I)
_PNG = b"\x89PNG\r\n\x1a\n"
_log = logging.getLogger("assistant.tools")


def _clean(value, limit):
    """One line of text made safe for the page (as template.js cleans it); "" for non-text."""
    if not isinstance(value, str):
        return ""
    text = re.sub(r'[<>"`]', "", value.replace("&", " and "))
    return " ".join(text.split())[:limit].strip()


def _tools(folder):
    try:
        return personal.usable_tool_dirs(folder)
    except Exception:  # noqa: BLE001  any problem means no cards
        return []


def _logo_path(tool_dir, name):
    """The tool's own PNG picture `name` (a plain file name), or None."""
    if not isinstance(name, str) or not _LOGO.match(name):
        return None
    path = personal.file_inside(tool_dir, name)
    if not path:
        return None
    try:
        with open(path, "rb") as f:
            return path if f.read(len(_PNG)) == _PNG else None
    except OSError:
        return None


def _card_name(card, at):
    value = card.get("id") if isinstance(card, dict) else None
    shown = _clean(value, LABEL_MAX) if isinstance(value, str) else ""
    return shown or f"number {at}"


def _shape(tool, tool_dir, card):
    """Return (the cleaned card, "") or (None, why it was skipped)."""
    if not isinstance(card, dict):
        return None, "it is not a {...} card"
    card_id, kind, section = card.get("id"), card.get("type"), card.get("section")
    if not isinstance(card_id, str) or not _ID.match(card_id):
        return None, "its id is not lower-case letters, digits and dashes"
    if not isinstance(kind, str) or kind not in CARD_TYPES:
        return None, f"its type is not one of {', '.join(sorted(CARD_TYPES))}"
    if not isinstance(section, str) or not _SECTION.match(section):
        return None, "its section is not a plain section id"
    label = _clean(card.get("label"), LABEL_MAX)
    if not label:
        return None, "it has no label"
    account = card.get("account")
    account = "" if account in (None, "") else account
    if account != "" and (not isinstance(account, str) or not card_runs.NAME.match(account)):
        return None, "its account is not a lower-case word"
    color = card.get("color")
    val = card.get("val")
    if isinstance(val, bool) or not isinstance(val, int) or not (
            VAL_RANGE[0] <= val <= VAL_RANGE[1]):
        val = DEFAULT_VAL
    after = card.get("after")
    links = card.get("links") if isinstance(card.get("links"), list) else []
    logo = None
    if _logo_path(tool_dir, card.get("logo")):
        logo = {"files": [f"{LOGO_ROUTE}{tool}/{card['logo']}"],
                "light": card.get("light") is True,
                "badge": _clean(card.get("badge"), BADGE_MAX)}
    return {
        "id": card_id,
        "label": label,
        "section": section,
        "type": kind,
        "color": color if isinstance(color, str) and _COLOR.match(color) else DEFAULT_COLOR,
        "val": val,
        "excerpt": _clean(card.get("excerpt"), EXCERPT_MAX),
        "wait": _clean(card.get("wait"), WAIT_MAX),
        "logo": logo,
        "account": account,
        "after": after if isinstance(after, str) and _ID.match(after) else "",
        "links": [x for x in links if isinstance(x, str) and _ID.match(x)],
    }, ""


def _read_tool(tool, tool_dir, seen):
    """The cleaned cards of one tool; ids in `seen` are skipped, and new ones added to it."""
    path = personal.file_inside(tool_dir, CARDS_FILE)
    if not path:
        return []
    try:
        with open(path, encoding="utf-8-sig") as f:
            data = json.load(f)
    except (OSError, ValueError) as exc:
        _log.warning("Tool %s: its %s cannot be read (%s); no cards from it", tool, CARDS_FILE,
                     exc.__class__.__name__)
        return []
    cards = data.get("cards") if isinstance(data, dict) else None
    if not isinstance(cards, list):
        _log.warning('Tool %s: its %s has no "cards" list; no cards from it', tool, CARDS_FILE)
        return []
    found = []
    for at, card in enumerate(cards, 1):
        shaped, why = _shape(tool, tool_dir, card)
        if shaped and shaped["id"] in seen:
            shaped, why = None, "another card already has its id"
        if shaped is None:
            _log.warning("Tool %s: card %s skipped: %s", tool, _card_name(card, at), why)
            continue
        seen.add(shaped["id"])
        found.append(shaped)
    return found


def read_cards(folder):
    """Return the cleaned cards of every listed, usable tool of the program in `folder`, in order.

    Each card holds id, label, section, type, color, val, excerpt, wait, logo ({files, light,
    badge} or None), account ("" for none), after ("" for none) and links.
    """
    found, seen = [], set()
    for tool, tool_dir in _tools(folder):
        try:
            found.extend(_read_tool(tool, tool_dir, seen))
        except Exception as exc:  # noqa: BLE001  one tool's problem never stops the rest
            _log.warning("Tool %s: its cards were not read (%s)", tool, exc.__class__.__name__)
    return found


def logo_file(folder, tool, name):
    """Return the PNG picture `name` of the listed, usable tool `tool`, or None."""
    try:
        for listed, tool_dir in _tools(folder):
            if listed == tool:
                return _logo_path(tool_dir, name)
    except Exception:  # noqa: BLE001  nothing is served
        return None
    return None


def missing_note(card_account):
    """Return "" for an account that can run, else the note saying why the card is not set up."""
    if not isinstance(card_account, str) or not card_account or card_account in card_runs.BUILT_IN:
        return ""
    if card_runs.script_for(card_account) is None:
        return "This node is not set up: no tool runs it."
    return card_runs.missing_note(card_account)


def needs_money(card):
    """Whether Financial Engines is the card's source: a portfolio account, or its section."""
    return bool(card.get("account")) and (
        card["account"] in card_runs.BUILT_IN or card.get("section") == "financial")


def money_gated(folder, node_id):
    """needs_money for the tool card `node_id`; True when no card says otherwise."""
    for card in read_cards(folder):
        if card["id"] == node_id:
            return needs_money(card)
    return True


def account(folder, node_id):
    """Return the account the tool card `node_id` names, or None when no card names one."""
    try:
        for card in read_cards(folder):
            if card["id"] == node_id:
                return card["account"] or None
    except Exception:  # noqa: BLE001  no account means the route starts nothing
        return None
    return None
