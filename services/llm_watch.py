"""The Local LLM node's "Check for new items" button (R-LLM-02 to R-LLM-05).

Reads a fixed list of public feeds, only when the button is pressed, and answers with each source's three latest items.
Nothing is saved, nothing about the person is sent (a request names only the assistant), and a source that fails gives
a note for that source alone. A result under 15 minutes old is answered again without reading.

Standard library plus httpx. Never raises to the route: a failure is a note on the source."""

import asyncio
import logging
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import urlparse

import httpx

import features

log = logging.getLogger("assistant.llm_watch")

CACHE_SECONDS = 15 * 60  # a result this young is shown again instead of reading again
TIMEOUT_SECONDS = 10  # one feed
MAX_BYTES = 2_000_000  # the biggest feed read; the largest of the eight is about 550 KB
ITEMS_PER_SOURCE = 3
TITLE_MAX = 200

# The fixed list. `feed` is what is read, `page` is the site's own page that the card links to, and `site` is the only
# domain (or a subdomain of it) an item link may point to. LM Studio and Unsloth have no feed, so they are links in the
# assessment only.
SOURCES = (
    {
        "id": "interconnects",
        "name": "Interconnects",
        "feed": "https://www.interconnects.ai/feed",
        "page": "https://www.interconnects.ai/",
        "site": "interconnects.ai",
    },
    {
        "id": "huggingface-blog",
        "name": "Hugging Face blog",
        "feed": "https://huggingface.co/blog/feed.xml",
        "page": "https://huggingface.co/blog",
        "site": "huggingface.co",
    },
    {
        "id": "ollama-blog",
        "name": "Ollama blog",
        "feed": "https://ollama.com/blog/rss.xml",
        "page": "https://ollama.com/blog",
        "site": "ollama.com",
    },
    {
        "id": "ollama-releases",
        "name": "Ollama releases",
        "feed": "https://github.com/ollama/ollama/releases.atom",
        "page": "https://github.com/ollama/ollama/releases",
        "site": "github.com",
    },
    {
        "id": "llama-cpp-releases",
        "name": "llama.cpp releases",
        "feed": "https://github.com/ggml-org/llama.cpp/releases.atom",
        "page": "https://github.com/ggml-org/llama.cpp/releases",
        "site": "github.com",
    },
    {
        "id": "mistral",
        "name": "Mistral news",
        "feed": "https://mistral.ai/news/rss",
        "page": "https://mistral.ai/news",
        "site": "mistral.ai",
    },
    {
        "id": "openjarvis-releases",
        "name": "OpenJarvis releases",
        "feed": "https://github.com/open-jarvis/OpenJarvis/releases.atom",
        "page": "https://github.com/open-jarvis/OpenJarvis/releases",
        "site": "github.com",
    },
    {
        "id": "localllama",
        "name": "r/LocalLLaMA",
        "feed": "https://www.reddit.com/r/LocalLLaMA/.rss",
        "page": "https://www.reddit.com/r/LocalLLaMA/",
        "site": "reddit.com",
    },
)

_cache = {"at": None, "result": None}
_lock = {"loop": None, "lock": None}


def _now():
    return time.time()


def request_headers():
    """What a read sends: the assistant's name and what it accepts. No cookie, no key, nothing about the person."""
    return {
        "User-Agent": features.user_agent(),
        "Accept": "application/atom+xml, application/rss+xml, application/xml, text/xml;q=0.9",
    }


def _local(tag):
    """The tag without its namespace."""
    return tag.rsplit("}", 1)[-1]


def _child_text(node, *names):
    for child in node:
        if _local(child.tag) in names and (child.text or "").strip():
            return child.text.strip()
    return ""


def _link(node):
    """An item's address: an RSS <link> text, or an Atom <link href> (the alternate one when there are several)."""
    chosen = ""
    for child in node:
        if _local(child.tag) != "link":
            continue
        href = child.get("href") or (child.text or "").strip()
        if href and (child.get("rel") in (None, "alternate") or not chosen):
            chosen = href
            if child.get("rel") in (None, "alternate"):
                break
    return chosen


def _date(text):
    """An ISO date (2026-10-30) from an RSS or Atom date, or "" when it cannot be read."""
    if not text:
        return ""
    try:
        when = parsedate_to_datetime(text)
    except (TypeError, ValueError):
        try:
            when = datetime.fromisoformat(text.replace("Z", "+00:00"))
        except ValueError:
            return ""
    if when.tzinfo is None:
        when = when.replace(tzinfo=timezone.utc)
    return when.astimezone(timezone.utc).date().isoformat()


def _on_site(link, site):
    """True for an https address on `site` or a subdomain of it, and nothing else."""
    parts = urlparse(link)
    host = (parts.hostname or "").lower()
    return parts.scheme == "https" and (host == site or host.endswith("." + site))


def parse_feed(text, site):
    """The three latest items of an RSS or Atom feed: [{title, link, date}], newest first.

    An item whose link is not an https address on `site` is left out. A feed that declares entities is refused
    (ValueError), and so is text that is not XML."""
    if "<!ENTITY" in text:
        raise ValueError("a feed may not declare entities")
    try:
        root = ET.fromstring(text)
    except ET.ParseError as exc:
        raise ValueError("not a feed") from exc
    items = []
    for node in root.iter():
        if _local(node.tag) not in ("item", "entry"):
            continue
        title = " ".join(_child_text(node, "title").split())[:TITLE_MAX]
        link = _link(node)
        if not title or not _on_site(link, site):
            continue
        date = _date(_child_text(node, "pubDate", "updated", "published", "date"))
        items.append({"title": title, "link": link, "date": date})
    if not items and _local(root.tag) not in ("rss", "feed", "RDF"):
        raise ValueError("not a feed")
    items.sort(
        key=lambda item: item["date"], reverse=True
    )  # a stable sort: an undated item keeps the feed's order
    return items[:ITEMS_PER_SOURCE]


def fetch_feed(url):
    """Read one feed address and return its text. Raises on a refusal, a redirect, a slow answer or a big feed."""
    with httpx.Client(
        timeout=TIMEOUT_SECONDS, follow_redirects=False, headers=request_headers()
    ) as client:
        with client.stream("GET", url) as response:
            if response.status_code != 200:
                raise OSError(f"status {response.status_code}")
            body = b""
            for chunk in response.iter_bytes():
                body += chunk
                if len(body) > MAX_BYTES:
                    raise OSError("feed too large")
    return body.decode("utf-8", errors="replace")


def _read_source(source, fetch):
    """One source's row: its items, or a note saying why there are none."""
    row = {key: source[key] for key in ("id", "name", "site", "page")}
    row.update(items=[], note="")
    try:
        row["items"] = parse_feed(fetch(source["feed"]), source["site"])
        if not row["items"]:
            row["note"] = "Nothing to show."
    except ValueError:
        row["note"] = "The answer was not a feed."
    except (OSError, httpx.HTTPError):
        row["note"] = "Could not be read right now."
    except Exception:  # a note on this source and nothing else: the others must still show
        log.exception("llm_watch: %s", source["id"])
        row["note"] = "Could not be read right now."
    return row


def _the_lock():
    """One lock per running event loop (a lock made in another loop cannot be waited on)."""
    loop = asyncio.get_running_loop()
    if _lock["loop"] is not loop:
        _lock.update(loop=loop, lock=asyncio.Lock())
    return _lock["lock"]


async def get_llm_watch(fetch=None):
    """Every source's latest items. One read at a time; a result under 15 minutes old is returned again."""
    fetch = fetch or fetch_feed
    async with _the_lock():
        now = _now()
        if _cache["result"] is not None and now - _cache["at"] < CACHE_SECONDS:
            return {**_cache["result"], "cached": True}
        rows = await asyncio.gather(*(asyncio.to_thread(_read_source, s, fetch) for s in SOURCES))
        result = {
            "ok": True,
            "checked": datetime.fromtimestamp(now, timezone.utc).isoformat(timespec="seconds"),
            "sources": list(rows),
        }
        _cache.update(at=now, result=result)
        return {**result, "cached": False}
