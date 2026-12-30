"""Model access in one place (client.py, gemini.py), plus the system prompt (prompt.py) and model routing (routing.py).
This file only re-exports the client API so `import llm; llm.MODELS` and `from llm import MODELS` keep working."""

from llm.client import (
    LONG_PROMPT_PRICES,
    MODELS,
    NEW_PRICES,
    PRICES,
    async_client,
    price_on,
    sync_client,
)
from llm.gemini import GeminiError, gemini_client

__all__ = [
    "LONG_PROMPT_PRICES",
    "MODELS",
    "NEW_PRICES",
    "PRICES",
    "GeminiError",
    "async_client",
    "gemini_client",
    "price_on",
    "sync_client",
]
