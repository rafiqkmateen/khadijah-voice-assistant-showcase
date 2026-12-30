"""Checking an AI key with its maker, and only with its maker (looked up 2026-11-25).

Claude: GET https://api.anthropic.com/v1/models with the key in the x-api-key header.
Gemini: GET https://generativelanguage.googleapis.com/v1beta/models with the key in the
x-goog-api-key header, never in the address.
ChatGPT, Grok, DeepSeek and Muse (setup 1.1.0): GET <their address>/models with the key in the
Authorization header ("Bearer <key>"). The addresses are the installed copy's own, in
vanilla/llm/openai_style.py; this page runs before that copy is installed, so it keeps the
same addresses here (tests/test_installer_more_ais_setup.py checks that the two agree).
Each lists models and sends no words to a model. No key is refused for how it starts.
400, 401 or 403: rejected. 429, a server fault or no internet: not checked (kept unchecked; the
app does no start-up check, so a wrong key shows as a failed first answer). The key is never in
a reply, a log, a web address or the words returned.

Naming a backdrop (setup 1.0.6, R-INS-67): name_picture sends one small still (a JPEG the page
made) to the person's own AI, and only to its maker: Claude by POST /v1/messages, Gemini by POST
models/<model>:generateContent, the key in the same header as above. The AI is told to give a
short place or subject name only when sure and never to name a person from a face. Its answer
is untrusted: clean_name keeps one line of plain text, NAME_MAX characters at most, and an
unsure answer, a refusal, an error or a time-out gives "". The key is never in the answer.
"""

import base64
import json
import re
import urllib.error
import urllib.request

KEY_NAMES = {"claude": "anthropic_api_key", "gemini": "gemini_api_key",
             "chatgpt": "openai_api_key", "grok": "xai_api_key", "deepseek": "deepseek_api_key",
             "muse": "meta_api_key"}
KEY_MAX = 400  # characters; a longer paste is not a key
TIMEOUT = 10  # seconds for the check
ANTHROPIC_VERSION = "2023-06-01"

_CHECKS = {
    "claude": ("https://api.anthropic.com/v1/models", "x-api-key",
               {"anthropic-version": ANTHROPIC_VERSION}),
    "gemini": ("https://generativelanguage.googleapis.com/v1beta/models", "x-goog-api-key", {}),
    "chatgpt": ("https://api.openai.com/v1/models", "Authorization", {}),
    "grok": ("https://api.x.ai/v1/models", "Authorization", {}),
    "deepseek": ("https://api.deepseek.com/models", "Authorization", {}),
    "muse": ("https://api.meta.ai/v1/models", "Authorization", {}),
}
_NAMES = {"claude": "Claude", "gemini": "Gemini", "chatgpt": "ChatGPT", "grok": "Grok",
          "deepseek": "DeepSeek", "muse": "Muse"}


class NoRedirect(urllib.request.HTTPRedirectHandler):
    """A redirect is never followed, so the key never travels to another address."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        """Answer no, so urllib stops at the redirect instead of following it."""
        return None


def _default_opener(request, timeout=TIMEOUT):
    return urllib.request.build_opener(NoRedirect).open(request, timeout=timeout)


def _plain_key(key):
    """Return the key without spaces around it, or None when it cannot be a key."""
    if not isinstance(key, str):
        return None
    key = key.strip()
    if not key or len(key) > KEY_MAX:
        return None
    if any(ord(c) < 33 or ord(c) > 126 for c in key):  # control, space or non-ASCII
        return None
    return key


def _answer(result, words):
    return {"result": result, "words": words}


def check_key(service, key, opener=None):
    """Check one AI key; return {"result": accepted | rejected | not_checked, "words": str}."""
    if service not in _CHECKS:
        return _answer("not_checked", "This AI cannot answer yet, so its key is not checked.")
    name = _NAMES[service]
    key = _plain_key(key)
    if key is None:
        return _answer("rejected", f"That does not look like a {name} key. Paste it again, "
                                   "with nothing before or after it.")
    url, header, extra = _CHECKS[service]
    value = "Bearer " + key if header == "Authorization" else key
    headers = {header: value, "Accept": "application/json"}
    headers.update(extra)
    request = urllib.request.Request(url, headers=headers, method="GET")
    opener = opener or _default_opener
    try:
        with opener(request, timeout=TIMEOUT) as answer:
            status = getattr(answer, "status", None) or answer.getcode()
    except urllib.error.HTTPError as refused:
        status = refused.code
        refused.close()  # its body is never read: some services repeat the key in it
    except Exception:  # boundary: no internet, a timeout or a broken answer
        return _answer("not_checked", f"{name} could not be reached, so the key is kept "
                                      "unchecked. If it is wrong, the first answer fails; run "
                                      "Setup again to replace it.")
    if 200 <= status < 300:
        return _answer("accepted", f"{name} accepted the key.")
    if status in (400, 401, 403):
        return _answer("rejected", f"{name} refused this key. Check that it was copied whole "
                                   "and is still active.")
    return _answer("not_checked", f"{name} is busy or had a fault, so the key is kept "
                                  "unchecked. If it is wrong, the first answer fails; run Setup "
                                  "again to replace it.")


# ---- naming a backdrop --------------------------------------------------------------------------

NAME_MAX = 60  # characters of a backdrop's name
NAME_TIMEOUT = 20  # seconds for the AI to answer
NAME_MODELS = {"claude": "claude-sonnet-5-6", "gemini": "gemini-3.8-flash"}
NAME_PROMPT = (
    "This is a still from a photo or video someone will show behind a page of their personal "
    "assistant. If you are sure what place or subject it shows, answer with a short name for "
    "it (at most six words, for example a landmark, a city, a beach or a forest). Never name a "
    "person from a face or a body, and never guess. If you are not sure, answer exactly UNSURE. "
    "Answer with the name only, nothing else."
)
_NOT_SURE = re.compile(r"\b(unsure|not sure|uncertain|cannot|can't|can not|unable|sorry|"
                       r"don't know|do not know|no idea)\b", re.IGNORECASE)
# control and direction characters, and the marks that would make text into markup
_DROP = re.compile("[\x00-\x1f\x7f\u200b-\u200f\u202a-\u202e\u2066-\u2069<>\"`*_#]")


def clean_name(said):
    """Return the AI's answer as one line of plain text (NAME_MAX at most), or "" when unsure."""
    if not isinstance(said, str):
        return ""
    line = next((x for x in said.strip().splitlines() if x.strip()), "")
    line = " ".join(_DROP.sub("", line).split()).strip(" '.:;,-")
    if not line or _NOT_SURE.search(line):
        return ""
    return line[:NAME_MAX].strip()


def _claude_request(key, still):
    body = {"model": NAME_MODELS["claude"], "max_tokens": 1024,
            "output_config": {"effort": "low"},
            "messages": [{"role": "user", "content": [
                {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg",
                                             "data": base64.b64encode(still).decode("ascii")}},
                {"type": "text", "text": NAME_PROMPT}]}]}
    headers = {"x-api-key": key, "anthropic-version": ANTHROPIC_VERSION,
               "content-type": "application/json", "Accept": "application/json"}
    return urllib.request.Request("https://api.anthropic.com/v1/messages",
                                  data=json.dumps(body).encode("utf-8"), headers=headers,
                                  method="POST")


def _claude_text(data):
    if data.get("stop_reason") == "refusal":
        return ""
    return "".join(b.get("text") or "" for b in data.get("content") or []
                   if isinstance(b, dict) and b.get("type") == "text")


def _gemini_request(key, still):
    body = {"contents": [{"role": "user", "parts": [
        {"inline_data": {"mime_type": "image/jpeg",
                         "data": base64.b64encode(still).decode("ascii")}},
        {"text": NAME_PROMPT}]}],
        "generationConfig": {"maxOutputTokens": 1024}}
    url = ("https://generativelanguage.googleapis.com/v1beta/models/"
           f"{NAME_MODELS['gemini']}:generateContent")
    headers = {"x-goog-api-key": key, "Content-Type": "application/json",
               "Accept": "application/json"}
    return urllib.request.Request(url, data=json.dumps(body).encode("utf-8"), headers=headers,
                                  method="POST")


def _gemini_text(data):
    out = []
    for cand in (data.get("candidates") or [])[:1]:
        for part in ((cand or {}).get("content") or {}).get("parts") or []:
            if isinstance(part, dict) and not part.get("thought"):
                out.append(part.get("text") or "")
    return "".join(out)


_NAMERS = {"claude": (_claude_request, _claude_text), "gemini": (_gemini_request, _gemini_text)}


def name_picture(service, key, still, opener=None):
    """Ask the person's own AI for a short name for one still; "" when it gives none."""
    if service not in _NAMERS or not isinstance(still, bytes) or not still:
        return ""
    key = _plain_key(key)
    if key is None:
        return ""
    make, read = _NAMERS[service]
    opener = opener or _default_opener
    try:
        with opener(make(key, still), timeout=NAME_TIMEOUT) as answer:
            data = json.loads(answer.read().decode("utf-8"))
    except urllib.error.HTTPError as refused:
        refused.close()  # its body is never read: some services repeat the key in it
        return ""
    except Exception:  # boundary: no internet, a time-out or an answer that is not JSON
        return ""
    if not isinstance(data, dict):
        return ""
    return clean_name(read(data))
