"""One small Haiku call for the side features (local digest, Great Debate). With no Claude key the same call goes to
the AI that answers first: Gemini, or one of the four in llm/openai_style.py.

`ask_small` puts a time limit, an hourly limit and plain notes around that call, for a card's own
question (Ask on the Flush card, Brief me on a calendar event). It offers the AI no tools, and
nothing of the question or the answer is logged or kept."""

import asyncio
import logging
from collections import deque

from llm import openai_style
from llm.text import response_text
from util.action_marks import without_action_marks
from util.errors import API_ERRORS
from util.ratelimit import take_slot
from util.runtime import rt
import settings

log = logging.getLogger("assistant.haiku")

ASK_WAIT_SECONDS = 20
TOO_MANY = "Too many questions this hour. Try again later."
NO_ANSWER = "The AI did not answer. Try again in a minute."
NO_AI = "No AI is set up."
_asks = deque()  # the times of the questions in the last hour, whoever asked


def reset_for_tests():
    """Forget the questions of the last hour, so one test never uses up another's."""
    _asks.clear()


async def haiku(system, user, max_tokens=300):
    if rt.ai is not None:
        client, model = rt.ai, settings.MODELS["haiku"]
    elif rt.default_key != "gemini":  # one of the four more AIs; it ignores max_tokens
        client, model = openai_style.client_for(rt, rt.default_key), settings.MODELS[rt.default_key]
    else:  # Gemini's thinking tokens come out of max_tokens too, so it gets its own floor
        client, model, max_tokens = rt.gemini, settings.MODELS["gemini"], max(max_tokens, settings.GEMINI_MAX_TOKENS)
    resp = await client.messages.create(
        model=model,
        max_tokens=max_tokens,
        system=system,
        messages=[{"role": "user", "content": user}],
    )
    return response_text(resp).strip()


def _an_ai_is_set_up():
    """Tell whether `haiku` has an AI to call."""
    first = getattr(rt, "default_key", None)
    return rt.ai is not None or openai_style.client_for(rt, first) is not None


async def ask_small(system, user, max_tokens):
    """Ask one small question. Return (answer, ""), or ("", a note that says why there is none)."""
    if not _an_ai_is_set_up():
        return "", NO_AI
    if not take_slot(_asks, settings.ASK_MAX_PER_HOUR):
        return "", TOO_MANY
    try:
        answer = await asyncio.wait_for(haiku(system, user, max_tokens), ASK_WAIT_SECONDS)
    except (*API_ERRORS, AttributeError, TypeError) as exc:
        # The last two: llm/gemini.py raises them for a reply of an unexpected shape.
        # Only the kind of error is logged: its words could repeat the question.
        log.warning("A small question got no answer: %s", type(exc).__name__)
        return "", NO_ANSWER
    answer = without_action_marks(answer).strip()
    return (answer, "") if answer else ("", NO_ANSWER)
