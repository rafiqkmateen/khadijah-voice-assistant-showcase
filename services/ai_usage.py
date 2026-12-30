"""Usage cards for ChatGPT, Grok, DeepSeek and Muse: one card for each AI whose key is saved.

Each card shows the use counted here (util/usage_tracker.py "more_ais") and only the figures the
company itself gave: the allowance headers of replies already made (llm/limits.py, ChatGPT and
Muse) and DeepSeek's balance (GET /user/balance). xAI's documentation describes no allowance
headers on its replies (read 2026-12-19), so Grok's card shows the use counted here only. While
the saved count cannot be read, a note stands in the place of the counted figures. A key never
reaches the page or the log.
"""

import asyncio
import logging
import re
from datetime import datetime

import features
from llm import limits, openai_style
from util import clock_style, usage_tracker

log = logging.getLogger("assistant.ai_usage")

COMPANY = {"chatgpt": "OpenAI", "grok": "xAI", "deepseek": "DeepSeek", "muse": "Meta"}
DEEPSEEK_BALANCE_URL = "https://api.deepseek.com/user/balance"
ASK_TIMEOUT = 10.0  # seconds
_AMOUNT = re.compile(r"-?\d{1,12}(\.\d{1,6})?\Z")
_CURRENCY = re.compile(r"[A-Z]{3}\Z")


def _key(cfg, ai):
    value = cfg.get(openai_style.BY_ID[ai].key_name) if isinstance(cfg, dict) else None
    return value.strip() if isinstance(value, str) else ""


def cards():
    """Return the page cards (util/tool_cards.py shape), one for each AI with a saved key."""
    cfg = features.saved_config()
    if not features.enabled("claude", cfg):
        return []
    found, after = [], "gemini-usage"
    for ai in openai_style.AIS:
        if not _key(cfg, ai.id):
            continue
        card_id = f"{ai.id}-usage"
        found.append({
            "id": card_id, "label": f"{ai.name} Usage", "section": "claude", "type": "aiusage",
            "color": "#ff8800", "val": 6, "excerpt": "",
            "wait": "", "logo": None, "after": after, "links": ["claude-usage"],
        })
        after = card_id
    return found


def _clock(stamp):
    return clock_style.clock(datetime.fromtimestamp(stamp))


def _counts(got):
    parts = []
    if got["requests_left"] is not None:
        parts.append(f"{got['requests_left']:,} requests")
    if got["tokens_left"] is not None:
        parts.append(f"{got['tokens_left']:,} tokens")
    return ", ".join(parts)


def _header_line(ai):
    """Return the allowance line from the last reply's headers, or None when none came."""
    got = limits.read(ai)
    if not got:
        return None
    read_at = _clock(got["read_at"])
    if ai == "muse":
        return f"This minute's allowance left: {_counts(got)} (read {read_at})."
    reset = got["reset_requests"] or got["reset_tokens"]
    when = f"; resets in {reset}" if reset else ""
    return f"Short-term allowance left: {_counts(got)} (read {read_at}{when})."


async def _deepseek_line(http, key):
    """Return DeepSeek's money-left line, or the could-not-read line on any failure."""
    try:
        resp = await http.get(DEEPSEEK_BALANCE_URL, timeout=ASK_TIMEOUT,
                              headers={"Authorization": "Bearer " + key,
                                       "Accept": "application/json"})
        if resp.status_code != 200:
            raise ValueError("status")
        infos = resp.json().get("balance_infos")
        shown = []
        for info in infos:
            currency, total = info.get("currency"), info.get("total_balance")
            if not (isinstance(currency, str) and _CURRENCY.match(currency)
                    and isinstance(total, str) and _AMOUNT.match(total)):
                raise ValueError("shape")
            shown.append(f"{total} {currency}")
        if not shown:
            raise ValueError("empty")
    except Exception as exc:  # noqa: BLE001  any failure shows no figure
        log.info("DeepSeek balance not read (%s)", exc.__class__.__name__)
        return {"text": f"Could not read this from {COMPANY['deepseek']} just now."}
    return {"text": "Money left: " + ", ".join(shown) + "."}


async def data(ai, http):
    """Return one card's figures, or None for an unknown AI or one with no saved key."""
    if ai not in openai_style.BY_ID:
        return None
    key = _key(features.saved_config(), ai)
    if not key:
        return None
    lines = []
    header = _header_line(ai)
    if header:
        lines.append({"text": header})
    if ai == "deepseek":
        lines.append(await _deepseek_line(http, key))
    card = {"ok": True, "name": openai_style.NAMES[ai], "lines": lines}
    mine = (await asyncio.to_thread(usage_tracker.stats))["more_ais"]
    if mine is None:  # the saved count cannot be read now: say so, and show no counted figure
        return {**card, "note": usage_tracker.UNREAD_NOTE}
    use = mine[ai]
    return {**card, "since": mine["since"], "turns": use["turns"], "tokens": use["total_tokens"],
            "usd": use["usd"]}
