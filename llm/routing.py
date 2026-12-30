"""Model routing: which model answers (Python rules first, one tiny classifier call as the last stage)."""

import asyncio
import logging
import re

from appstate import classifier_calls, routing
from util.errors import API_ERRORS
from llm.text import response_text
from util.runtime import rt
from settings import (
    CLASSIFIER_MAX_PER_HOUR,
    CLASSIFIER_TIMEOUT_SECONDS,
    EASY_PATTERNS,
    HEAVY_TRIGGERS,
    MODEL_IDLE_RESET_SECONDS,
    MODELS,
    SONNET_EFFORT,
    THINK_HARD_PATTERN,
)
from util.logutil import warn_once
from util.ratelimit import take_slot

log = logging.getLogger("assistant")


def split_heavy(user_text):
    """(is_heavy, text with the trigger phrase removed). Only the user's own message is checked."""
    if not THINK_HARD_PATTERN.search(user_text):
        return False, user_text
    stripped = re.sub(r"\s+", " ", THINK_HARD_PATTERN.sub(" ", user_text)).strip(" ,.;:-")
    return True, stripped


HEAVY_RE = [re.compile(rf"\b{re.escape(p)}(?:s|es|ing)?\b", re.I) for p in HEAVY_TRIGGERS]
EASY_RE = [re.compile(p, re.I) for p in EASY_PATTERNS]
TASK_QUESTION = re.compile(r"\btasks?\b", re.I)

CLASSIFIER_SYSTEM = (
    "Classify the user's request as EASY if a short factual or conversational answer is enough, "
    "or HARD if it needs planning, writing, analysis or multi-step reasoning. "
    "Answer with exactly one word, EASY or HARD."
)


def active_badge():
    active = routing["active"]
    stronger = active in ("sonnet", "opus")
    model_name = MODELS.get(active, active)
    return {"model": model_name, "effort": SONNET_EFFORT if stronger else None, "auto": False}


def expire_idle_model(now):
    """True after MODEL_IDLE_RESET_SECONDS with no message; a picked model then goes back."""
    if now - routing["last_msg"] <= MODEL_IDLE_RESET_SECONDS:
        return False
    if routing["active"] != rt.default_key:  # any pick goes back, Haiku too when another AI answers first
        routing["active"] = rt.default_key
    return True


def stale_badge(now):
    """The badge to send when the quiet time is over and the page shows another model, else None."""
    if not expire_idle_model(now):
        return None
    badge = active_badge()
    return None if routing.get("shown") in (None, badge["model"]) else badge


async def classify(text):
    """Stage three: one tiny Haiku call (no effort setting). Anything but exactly EASY/HARD counts as EASY."""
    if rt.ai is None or not take_slot(classifier_calls, CLASSIFIER_MAX_PER_HOUR):  # no Anthropic key: nothing to ask
        return "EASY"
    try:
        resp = await asyncio.wait_for(
            rt.ai.messages.create(
                model=MODELS["haiku"],
                max_tokens=8,
                system=CLASSIFIER_SYSTEM,
                messages=[{"role": "user", "content": text[:500]}],
            ),
            CLASSIFIER_TIMEOUT_SECONDS,
        )
        word = response_text(resp)
        return word if word in ("EASY", "HARD") else "EASY"
    except API_ERRORS as e:
        warn_once(log, "model classifier", e)
        print(f"  Classifier failed ({type(e).__name__}); treating as EASY", flush=True)
        return "EASY"


async def route(user_text, activated=False):
    """(verdict, source). Looks only at the user's own words. verdict is EASY or HARD."""
    words = len(user_text.split())
    # never auto-upgrade: greeting, task questions, short small talk
    if activated or TASK_QUESTION.search(user_text) or (words < 8 and any(p.search(user_text) for p in EASY_RE)):
        return "EASY", "exempt"
    if words > 40 or any(p.search(user_text) for p in HEAVY_RE):
        return "HARD", "rule"
    if words < 8 or any(p.search(user_text) for p in EASY_RE):
        return "EASY", "rule"
    return await classify(user_text), "check"
