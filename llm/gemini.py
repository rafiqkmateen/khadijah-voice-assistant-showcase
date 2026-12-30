"""Gemini access (the Interactions API), shaped like the Anthropic client so the rest of the code does not care.

`gemini_client(...).messages.create(model=, messages=, system=, max_tokens=)` returns an object with `.content` (blocks with
`.type` / `.text`), `.stop_reason` ("end_turn" or "max_tokens") and `.usage` (`.input_tokens`, `.output_tokens` and
`.thought_tokens`, or None when the reply has no usage block), so llm.text.response_text, chat._ask_model and
usage_tracker.record work on it unchanged. The figures are as Google sent them: usage_tracker.record checks them, so an
odd one never costs the reply.

- Plain httpx on the shared client; no new package. The key goes in the `x-goog-api-key` header, never in the URL, and is
  never printed or logged.
- gemini-3.8-flash cannot switch thinking off, and thought tokens are paid out of max_output_tokens (the same failure as
  RAF-25 on Haiku), so thinking is held at a low level and the cost tracker counts the thought tokens as output.
- GeminiError is an httpx.HTTPError, so errors.API_ERRORS already catches it.
- `python -m llm.gemini` is a probe: one single-turn and one multi-turn call, printed without the key (Guide, Gemini).
"""

import asyncio
import sys
from types import SimpleNamespace

import httpx

from llm.client import MODELS, REPLY_TIMEOUT, note_model

URL = "https://generativelanguage.googleapis.com/v1beta/interactions"


class GeminiError(httpx.HTTPError):
    """A Gemini call that failed: an HTTP error status, a failed or empty interaction. Carries no key."""


def _text_of(content):
    """The text of a history turn: a plain string, or a list of blocks."""
    if isinstance(content, str):
        return content
    return "".join(b.get("text", "") if isinstance(b, dict) else getattr(b, "text", "") for b in content or [])


def build_steps(messages):
    """Chat history -> Interactions input steps. Consecutive turns by the same role are merged into one step first
    (the API expects the roles to alternate), and empty turns are dropped."""
    merged = []
    for m in messages:
        role = "model" if m.get("role") == "assistant" else "user"
        text = _text_of(m.get("content")).strip()
        if not text:
            continue
        if merged and merged[-1][0] == role:
            merged[-1] = (role, merged[-1][1] + "\n" + text)
        else:
            merged.append((role, text))
    steps = []
    for role, text in merged:
        if role == "user":
            steps.append({"type": "user_input", "content": text})
        else:
            steps.append({"type": "model_output", "content": [{"type": "text", "text": text}]})
    return steps


def _reply_text(steps):
    """Only the model_output steps' text; thought steps are never read, spoken or shown."""
    out = []
    for step in steps or []:
        if step.get("type") != "model_output":
            continue
        content = step.get("content")
        if isinstance(content, str):
            out.append(content)
            continue
        for part in content or []:
            if isinstance(part, dict) and part.get("type", "text") == "text":
                out.append(part.get("text") or "")
    return "".join(out).strip()


def _usage(block):
    """The reply's usage figures as Google sent them, unchecked, or None when it has no usage block."""
    if not isinstance(block, dict):
        return None
    return SimpleNamespace(
        input_tokens=block.get("total_input_tokens"),
        output_tokens=block.get("total_output_tokens"),
        thought_tokens=block.get("total_thought_tokens"),
    )


def parse_response(data):
    """The Interactions response -> an Anthropic-shaped object. Raises GeminiError for a failed interaction."""
    status = data.get("status")
    if status not in ("completed", "incomplete"):
        raise GeminiError(f"Gemini interaction status {status!r}")
    text = _reply_text(data.get("steps"))
    blocks = [SimpleNamespace(type="text", text=text)] if text else []
    return SimpleNamespace(
        content=blocks,
        stop_reason="max_tokens" if status == "incomplete" else "end_turn",
        usage=_usage(data.get("usage")),
    )


def _error_detail(resp):
    """A short, key-free description of an error response."""
    try:
        err = resp.json().get("error", {})
        return str(err.get("message") or err.get("status") or "")[:200]
    except (ValueError, AttributeError):
        return resp.text[:200]


class _Messages:
    def __init__(self, api_key, http_client, on_usage, thinking_level, revision):
        self._key = api_key
        self._http = http_client
        self._on_usage = on_usage
        self._thinking = thinking_level
        self._revision = revision

    async def create(self, *, model, messages, system="", max_tokens=1024, **_ignored):
        steps = build_steps(messages)
        if not steps or steps[-1]["type"] != "user_input":
            raise GeminiError("Gemini needs the last turn to be the user's")
        body = {
            "model": model,
            "input": steps,
            "generation_config": {"max_output_tokens": max_tokens, "thinking_level": self._thinking},
            "store": False,
        }
        if system:
            body["system_instruction"] = system
        headers = {"x-goog-api-key": self._key, "Content-Type": "application/json"}
        if self._revision:
            headers["Api-Revision"] = self._revision
        resp = await self._http.post(URL, json=body, headers=headers, timeout=REPLY_TIMEOUT)
        if resp.status_code >= 400:
            raise GeminiError(f"Gemini HTTP {resp.status_code}: {_error_detail(resp)}")
        try:
            data = resp.json()
        except ValueError:
            raise GeminiError("Gemini returned a reply that is not JSON") from None
        result = parse_response(data)
        if self._on_usage:  # the callback rewrites claude_usage.json: keep that file write off the event loop
            await asyncio.to_thread(self._on_usage, model, result.usage)
        note_model(model)
        return result


def gemini_client(api_key, http_client, on_usage=None, thinking_level="low", revision=""):
    return SimpleNamespace(messages=_Messages(api_key, http_client, on_usage, thinking_level, revision))


async def _probe():
    import settings
    from util.config_loader import load_config

    cfg = load_config()
    key = str(cfg.get("gemini_api_key") or "").strip()
    if not key:
        print('config.json has no "gemini_api_key" yet')
        return 1
    seen = []
    async with httpx.AsyncClient(timeout=30) as http:
        client = gemini_client(
            key,
            http,
            on_usage=lambda model, usage: seen.append((model, usage)),
            thinking_level=settings.GEMINI_THINKING_LEVEL,
            revision=settings.GEMINI_API_REVISION,
        )
        cases = {
            "single turn": ([{"role": "user", "content": "Say the word ready."}], ""),
            "multi turn + system": (
                [
                    {"role": "user", "content": "My favourite colour is green."},
                    {"role": "user", "content": "Remember that."},
                    {"role": "assistant", "content": "Noted, your favourite colour is green."},
                    {"role": "user", "content": "What is my favourite colour? Answer in one short sentence."},
                ],
                "You are a terse assistant.",
            ),
        }
        failed = 0
        for name, (msgs, system) in cases.items():
            try:
                r = await client.messages.create(model=MODELS["gemini"], messages=msgs, system=system, max_tokens=1024)
                text = "".join(b.text for b in r.content)
                # which figures came, by name only: their check is in usage_tracker, not to be imported here
                given = [figure for figure, value in vars(r.usage or SimpleNamespace()).items() if value is not None]
                print(f"{name}: OK stop={r.stop_reason} usage figures given={given}")
                print(f"  reply: {text!r}")
                failed += 0 if text else 1
            except (GeminiError, httpx.HTTPError) as e:
                print(f"{name}: FAILED {type(e).__name__}: {e}")
                failed += 1
        print(f"usage callbacks seen: {len(seen)}")
        print("RESULT:", "ALL OK" if not failed else f"{failed} FAILED")
        return failed


if __name__ == "__main__":
    sys.exit(1 if asyncio.run(_probe()) else 0)
