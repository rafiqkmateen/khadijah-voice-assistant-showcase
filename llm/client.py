"""Model access in one place (review finding 21): model IDs, prices, client settings, usage tracking.

- MODELS / PRICES / NEW_PRICES / LONG_PROMPT_PRICES / CACHE_PRICES / LONG_PROMPT_CACHE_PRICES are
  the only place a model ID or price is written.
- Clients get a real timeout and the SDK's own retry with backoff (this replaces the hand-rolled 5 x 5 s loop
  and the monkey-patched ai.messages.create).
- A wrapper records usage after every messages.create via a callback (usage_tracker.record), so this package never
  imports usage_tracker and the two cannot form an import cycle. Anything else on the client (streaming, etc.)
  passes straight through, untracked.
"""

import asyncio

import anthropic

MODELS = {
    "haiku": "claude-haiku-5-5",
    "sonnet": "claude-sonnet-5-6",
    "opus": "claude-opus-5-6",  # picked by name only, never by model routing or "think hard"
    "gemini": "gemini-3.8-flash",  # Google, through llm/gemini.py; picked by voice only, never by model routing
}  # the only allowed models (Haiku 5.5 and Gemini 3.8 Flash since 09-OCT-26, Sonnet 5.6 and Opus 5.6 since 24-DEC-26)

# USD per million tokens (input, output). Checked against platform.claude.com/docs: Sonnet and Opus 23-DEC-26,
# Haiku 09-OCT-26.
PRICES = {
    "claude-sonnet-5-6": (2.00, 10.00),
    "claude-opus-5-6": (4.00, 20.00),
    # Haiku 5.5: the rates up to 100,000 prompt tokens; for a longer prompt see LONG_PROMPT_PRICES.
    "claude-haiku-5-5": (0.10, 0.50),
    # Gemini 3.8 Flash: promotional rate through 31 DEC 2026; the next one is in NEW_PRICES.
    "gemini-3.8-flash": (0.75, 3.75),
}

# A price that changes on a known day: model -> (first day, input, output). Thinking is inside the
# output price. From aistudio.google.com/docs/pricing, read 24-DEC-26.
NEW_PRICES = {"gemini-3.8-flash": ("2027-01-01", 1.50, 7.50)}

# A model priced by prompt length: (prompt tokens, input, output). A prompt with more tokens than that, cached ones
# included, pays these rates for all its input and output; its cached tokens pay
# LONG_PROMPT_CACHE_PRICES. Checked against platform.claude.com/docs 24-DEC-26.
LONG_PROMPT_PRICES = {"claude-haiku-5-5": (100_000, 0.50, 2.50)}

# Claude's prompt cache: (read, write kept 5 minutes, write kept 1 hour). Claude gives these tokens
# apart from its input figure; no other AI is charged for them here, so none has a row.
# From platform.claude.com/docs/en/about-claude/pricing, read 25-DEC-26.
CACHE_PRICES = {
    "claude-sonnet-5-6": (0.10, 2.50, 4.00),
    "claude-opus-5-6": (0.20, 5.00, 8.00),
    "claude-haiku-5-5": (0.01, 0.125, 0.20),
}
# The same for a prompt over the length in LONG_PROMPT_PRICES.
LONG_PROMPT_CACHE_PRICES = {"claude-haiku-5-5": (0.05, 0.625, 1.00)}

# ChatGPT, Grok, DeepSeek and Muse (setup 1.1.0): their models and prices come from their one
# table in llm/openai_style.py, so a model ID or a price is still written in one place only.
from llm.openai_style import MODELS as _MORE_MODELS, PRICES as _MORE_PRICES  # noqa: E402

MODELS.update(_MORE_MODELS)
PRICES.update(_MORE_PRICES)


def price_on(model, day):
    """Return a model's (input, output) price on a day ("YYYY-MM-DD"), or None when it has none."""
    new = NEW_PRICES.get(model)
    return new[1:] if new and day >= new[0] else PRICES.get(model)


# The model family that answered last (haiku, sonnet, opus, gemini), for the disc's middle ring (services/health.py).
last_answer = {"family": None}


def note_model(model):
    """Remember which family a model ID belongs to. Called after every Claude reply here; llm/gemini.py calls it too."""
    name = str(model or "").lower()
    for family in ("haiku", "sonnet", "opus", "gemini"):
        if family in name:
            last_answer["family"] = family
            return
    for key, model_id in MODELS.items():  # the four more AIs: their key, by their exact model ID
        if model_id.lower() == name:
            last_answer["family"] = key
            return


REPLY_TIMEOUT = 45.0  # seconds; a plain number, because the SDK rejects httpx.Timeout objects (it uses httpx2)
MAX_RETRIES = 4


def _without_thinking(kwargs):
    """Haiku 5.5 thinks before it answers unless told not to, and the thinking is paid for out of max_tokens: at 300
    tokens it often used all of them and the reply had no text at all (Troubleshooting, "the assistant went silent"). Every Haiku
    call therefore sends thinking disabled, unless the caller sets `thinking` itself. Sonnet and Opus are left alone:
    they refuse a request that turns thinking off, and use effort."""
    if kwargs.get("model") == MODELS["haiku"] and "thinking" not in kwargs:
        return {**kwargs, "thinking": {"type": "disabled"}}
    return kwargs


class _TrackedMessages:
    def __init__(self, raw, on_usage):
        self._raw = raw
        self._on_usage = on_usage

    def _record(self, kwargs, resp):
        if self._on_usage:
            self._on_usage(kwargs.get("model"), getattr(resp, "usage", None))

    def __getattr__(self, name):
        return getattr(self._raw, name)


class _TrackedAsyncMessages(_TrackedMessages):
    async def create(self, *args, **kwargs):
        resp = await self._raw.create(*args, **_without_thinking(kwargs))
        note_model(kwargs.get("model"))
        if self._on_usage:  # the callback rewrites claude_usage.json: keep that file write off the event loop
            await asyncio.to_thread(self._record, kwargs, resp)
        return resp


class _TrackedSyncMessages(_TrackedMessages):
    def create(self, *args, **kwargs):
        resp = self._raw.create(*args, **_without_thinking(kwargs))
        note_model(kwargs.get("model"))
        self._record(kwargs, resp)
        return resp


class _TrackedClient:
    def __init__(self, client, messages):
        self._client = client
        self.messages = messages

    def __getattr__(self, name):
        return getattr(self._client, name)


def async_client(api_key, on_usage=None, timeout=REPLY_TIMEOUT, max_retries=MAX_RETRIES):
    c = anthropic.AsyncAnthropic(api_key=api_key, timeout=timeout, max_retries=max_retries)
    return _TrackedClient(c, _TrackedAsyncMessages(c.messages, on_usage))


def sync_client(api_key, on_usage=None, timeout=REPLY_TIMEOUT, max_retries=MAX_RETRIES):
    c = anthropic.Anthropic(api_key=api_key, timeout=timeout, max_retries=max_retries)
    return _TrackedClient(c, _TrackedSyncMessages(c.messages, on_usage))
