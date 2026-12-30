"""Clients created once at startup: the tracked Anthropic client, the Gemini client and the shared HTTP client."""

import httpx

import llm
from llm import openai_style
import settings
from appstate import routing
from util import usage_tracker


class Runtime:
    """ai: the Anthropic client from llm.client (45 s timeout, SDK retry, every call recorded in the cost tracker), or
    None when config.json has no anthropic_api_key. http_client: one shared httpx client for TTS, Tavily, ESPN and Gemini.
    gemini: the Gemini client (llm/gemini.py), or None when config.json has no gemini_api_key. default_key: the model a
    reply starts on: "haiku", unless another AI was picked at Setup or there is no Anthropic key.
    All are None until init_runtime() runs."""

    ai = None
    http_client = None
    gemini = None
    more = {}  # ChatGPT, Grok, DeepSeek and Muse by id (llm/openai_style.py), each only with its key
    default_key = settings.DEFAULT_MODEL_KEY


rt = Runtime()


def _picked_ai():
    """config.json "ai_service" (claude, gemini, or one of the four in llm/openai_style.py,
    written by Setup), or "" when unset."""
    try:
        value = settings.load_config().get("ai_service")
    except (RuntimeError, OSError, ValueError, AttributeError):
        return ""
    return value.strip().lower() if isinstance(value, str) else ""


def init_runtime():
    settings.load()
    if not (settings.ANTHROPIC_API_KEY or settings.GEMINI_API_KEY
            or any(settings.MORE_AI_KEYS.values())):
        raise RuntimeError(
            "No AI key yet (an Anthropic, Gemini, OpenAI, xAI, DeepSeek or Meta key). Type it once: .venv\\Scripts\\python.exe scripts\\python\\set_key.py anthropic_api_key"
        )
    rt.ai = llm.async_client(settings.ANTHROPIC_API_KEY, on_usage=usage_tracker.record) if settings.ANTHROPIC_API_KEY else None
    rt.http_client = httpx.AsyncClient(timeout=30)
    rt.gemini = (
        llm.gemini_client(
            settings.GEMINI_API_KEY,
            rt.http_client,
            on_usage=usage_tracker.record,
            thinking_level=settings.GEMINI_THINKING_LEVEL,
            revision=settings.GEMINI_API_REVISION,
        )
        if settings.GEMINI_API_KEY
        else None
    )
    rt.more = {
        a.id: openai_style.openai_style_client(a.id, settings.MORE_AI_KEYS[a.id], rt.http_client,
                                               on_usage=usage_tracker.record)
        for a in openai_style.AIS
        if settings.MORE_AI_KEYS.get(a.id)
    }
    # Without a pick at Setup (or one Setup no longer offers, such as Copilot or Perplexity) the
    # first AI with a key answers first: Claude, then Gemini, then the four in their table order.
    if rt.ai is not None:
        rt.default_key = settings.DEFAULT_MODEL_KEY
    elif rt.gemini is not None:
        rt.default_key = "gemini"
    else:
        rt.default_key = next(iter(rt.more))
    picked = _picked_ai()  # the AI picked at Setup answers first when its key is there
    if picked == "gemini" and rt.gemini is not None:
        rt.default_key = "gemini"
    elif picked == "claude" and rt.ai is not None:
        rt.default_key = settings.DEFAULT_MODEL_KEY
    elif picked in rt.more:
        rt.default_key = picked
    routing["active"] = rt.default_key
    return rt
