"""Four more AIs on one OpenAI-style chat/completions client: ChatGPT, Grok, DeepSeek and Muse.

The installed copy's own file (setup 1.1.0). AIS is the one table: each AI's id, shown name, key
name, the words for its key, address, model, price (USD per million tokens, input and output)
and the words that switch to it. llm/client.py takes MODELS and PRICES from here, settings.py
the manual list, voice/commands.py the switch words. Nothing is special for any one maker.

`openai_style_client(ai_id, key, http_client).messages.create(model=, messages=, system=)`
returns what llm/gemini.py's client returns (content blocks with .type and .text, stop_reason
"end_turn" or "max_tokens", usage.input_tokens and usage.output_tokens, or usage None when the
reply has no usage block), so chat._ask_model, llm.text.response_text and usage_tracker.record
work on it unchanged. The figures are as the company sent them: usage_tracker.record checks
them, so an odd one never costs the reply.

- The request body is exactly {"model", "messages"}; the system prompt is the first message.
  A caller's max_tokens is accepted and ignored: the makers name the limit differently, and
  a small one can leave a reasoning model with no words.
- The key goes only in the Authorization header. It is never printed, logged or put in an
  error's words, even when a maker repeats it in its answer.
- Every failure is an OpenAIStyleError, an httpx.HTTPError, so errors.API_ERRORS catches it.
- Only the reply's own text is read; reasoning text is never read, spoken or shown.

This file imports nothing from llm at load: llm/client.py imports it.
"""

import asyncio
from collections import namedtuple
from types import SimpleNamespace

import httpx

AI = namedtuple("AI", "id name key_name key_words base model price words")

AIS = (
    AI("chatgpt", "ChatGPT", "openai_api_key", "an OpenAI key", "https://api.openai.com/v1",
       "gpt-6-luna", (0.10, 0.50),
       (r"chat\s*g\s*p\s*t", r"chat\s*g\s*b\s*t", r"chad\s*g\s*p\s*t", r"g\s*p\s*t")),
    AI("grok", "Grok", "xai_api_key", "an xAI key", "https://api.x.ai/v1",
       "grok-4.3", (1.25, 2.50),
       (r"grok", r"grokk", r"grock", r"groc")),
    AI("deepseek", "DeepSeek", "deepseek_api_key", "a DeepSeek key", "https://api.deepseek.com",
       "deepseek-flash", (0.30, 1.20),  # DeepSeek's peak price, the higher of its two
       (r"deep\s*seek", r"deep\s*sik", r"deep\s*sick", r"deep\s*seik")),
    AI("muse", "Muse", "meta_api_key", "a Meta key", "https://api.meta.ai/v1",
       "muse-ember-1.1", (0.07, 0.35),
       (r"muse", r"muze", r"mews", r"meta(?:\s*ai)?")),
)

BY_ID = {a.id: a for a in AIS}
NAMES = {a.id: a.name for a in AIS}
MODELS = {a.id: a.model for a in AIS}
PRICES = {a.model: a.price for a in AIS}
# every AI she can be switched to, by the name she says: Claude's three and Gemini, then these four
SWITCH_NAMES = ("Haiku", "Sonnet", "Opus", "Gemini", *NAMES.values())

REPLY_TIMEOUT = 90.0  # seconds: twice llm/client.py's, because these models think before answering


class OpenAIStyleError(httpx.HTTPError):
    """A call to one of the four that failed: an error status, an odd reply. Carries no key."""


def shown_name(key):
    """Return the name to say and show for a model key: "ChatGPT", or "Gemini" for "gemini"."""
    return NAMES.get(key) or str(key).title()


def client_for(runtime, key):
    """Return the client that answers for a model key, or None when its key is not saved."""
    if key in BY_ID:
        return runtime.more.get(key)
    if key == "gemini":
        return runtime.gemini
    return runtime.ai


def _text_of(content):
    """Return the text of a history turn: a plain string, or a list of blocks."""
    if isinstance(content, str):
        return content
    return "".join(b.get("text", "") if isinstance(b, dict) else getattr(b, "text", "")
                   for b in content or [])


def build_messages(messages, system=""):
    """Turn chat history into chat/completions messages.

    The system prompt goes first, consecutive turns of one role are merged (as llm/gemini.py
    build_steps does) and empty turns dropped. The last turn must be the person's.
    """
    merged = []
    for m in messages:
        role = "assistant" if m.get("role") == "assistant" else "user"
        text = _text_of(m.get("content")).strip()
        if not text:
            continue
        if merged and merged[-1]["role"] == role:
            merged[-1]["content"] += "\n" + text
        else:
            merged.append({"role": role, "content": text})
    if not merged or merged[-1]["role"] != "user":
        raise OpenAIStyleError("the last turn must be the person's")
    return ([{"role": "system", "content": system}] if system else []) + merged


def _reply_text(content):
    """Return the reply's own words: a string, or a list of text parts."""
    if content is None:
        return ""
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        return "".join(p.get("text") or "" for p in content
                       if isinstance(p, dict) and p.get("type", "text") == "text").strip()
    raise TypeError("content")


def _usage(block):
    """Return the reply's usage figures as they were sent, unchecked, or None with no block."""
    if not isinstance(block, dict):
        return None
    return SimpleNamespace(input_tokens=block.get("prompt_tokens"),
                           output_tokens=block.get("completion_tokens"))


def parse_response(data):
    """Turn a chat/completions reply into an Anthropic-shaped object; raise OpenAIStyleError."""
    try:
        choice = data["choices"][0]
        text = _reply_text(choice["message"].get("content"))
        finish = choice.get("finish_reason")
        usage = _usage(data.get("usage"))
    except (KeyError, IndexError, TypeError, AttributeError):
        raise OpenAIStyleError("the reply had an unexpected shape") from None
    return SimpleNamespace(
        content=[SimpleNamespace(type="text", text=text)] if text else [],
        stop_reason="max_tokens" if finish == "length" else "end_turn",
        usage=usage,
    )


def _error_detail(resp, key):
    """Describe an error answer briefly, with the key taken out wherever it appears."""
    try:
        err = resp.json().get("error") or {}
        detail = str(err.get("message") or err.get("type") or err.get("code") or "")
    except (ValueError, AttributeError):
        detail = resp.text
    return detail.replace(key, "[key]")[:200] if key else detail[:200]


class _Messages:
    def __init__(self, ai, api_key, http_client, on_usage):
        self._ai = ai
        self._key = api_key
        self._http = http_client
        self._on_usage = on_usage

    async def create(self, *, model, messages, system="", max_tokens=None, **_ignored):
        name = self._ai.name
        body = {"model": model, "messages": build_messages(messages, system)}
        headers = {"Authorization": "Bearer " + self._key, "Content-Type": "application/json",
                   "Accept": "application/json"}
        resp = await self._http.post(self._ai.base + "/chat/completions", json=body,
                                     headers=headers, timeout=REPLY_TIMEOUT)
        from llm import limits  # here, not at load, as note_model below

        limits.note(self._ai.id, getattr(resp, "headers", None))  # this reply's own headers
        if resp.status_code >= 400:
            raise OpenAIStyleError(
                f"{name} HTTP {resp.status_code}: {_error_detail(resp, self._key)}")
        try:
            data = resp.json()
        except ValueError:
            raise OpenAIStyleError(f"{name} returned a reply that is not JSON") from None
        if not isinstance(data, dict):
            raise OpenAIStyleError(f"{name} returned a reply of an unexpected shape")
        result = parse_response(data)
        if self._on_usage:  # the callback rewrites claude_usage.json: keep it off the event loop
            await asyncio.to_thread(self._on_usage, model, result.usage)
        from llm.client import note_model  # here, not at load: llm/client.py imports this file

        note_model(model)
        return result


def openai_style_client(ai_id, api_key, http_client, on_usage=None):
    """Return the client for one of the four AIs, on the app's shared httpx client."""
    return SimpleNamespace(messages=_Messages(BY_ID[ai_id], api_key, http_client, on_usage))
