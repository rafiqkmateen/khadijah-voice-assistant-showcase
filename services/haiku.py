"""One small Haiku call for the side features (local digest, Great Debate). With no Claude key the same call goes to
the AI that answers first: Gemini, or one of the four in llm/openai_style.py."""

from llm import openai_style
from llm.text import response_text
from util.runtime import rt
import settings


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
