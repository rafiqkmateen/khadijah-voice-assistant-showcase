"""Google News for the Google News card: the top stories, the category sections, the person's followed topics and searches, each as
story groups (a lead story and its related headlines), every one with its real article link.

Only Google's public RSS feeds are read (https://news.google.com/rss...): no Google page is scraped and no internal Google call is
made. Every feed answer is cached five minutes, every outbound fetch is time-boxed and size-capped, and a network failure never
raises: the route answers {"ok": false, "groups": [], "reason": "..."} so the card shows a plain line.

Story groups: Google's own clustering is used first. A feed item's <description> holds the story's grouped headlines as HTML list
items (<li><a href=...>headline</a> <font>source</font></li>); those become the item's related headlines. An item whose description
carries no group is clustered with the feed's other single items by title similarity (shared significant words), the first item
in feed order leading the group. An item already listed as a related headline of an earlier group is not shown again.

The edition (language and country of the stories) is config.json's google_news.edition {hl, gl, ceid}; when it is not set
the built-in fallback is hl=en-US&gl=US&ceid=US:en. A followed topic or local place with no Google id (only a name) is read as a
quoted search for its name.

Headlines are compared by their full text, in any script (Chinese, Arabic, Russian ...), never only by their Latin letters.

No pictures: the card draws headlines, sources and times only, so news.google.com is the only host this file ever calls.
A feed is parsed and grouped off the event loop (asyncio.to_thread), and at most NEWS_ITEMS_MAX of its items are grouped, so a
large or odd feed never holds up the WebSocket, the voice or another route."""

import asyncio
import hashlib
import logging
import os
import re
import time
import xml.etree.ElementTree as ET
from collections import OrderedDict
from datetime import timezone
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from urllib.parse import quote, urljoin, urlparse

import httpx
from fastapi import APIRouter, Request
from fastapi.responses import Response

import features
import settings
from routes.security import same_origin_local
from util.jsonfile import read_json
from util.logutil import warn_once
from util.runtime import rt
from util.safe_feed import refuse_entities

log = logging.getLogger("assistant.news")
router = APIRouter()

# ---- Google's public feeds ----
NEWS_HOST = "news.google.com"
# The edition used when config.json's google_news.edition is not set (or is not a complete, valid set of three).
DEFAULT_EDITION = {"hl": "en-US", "gl": "US", "ceid": "US:en"}
_HL_RE = re.compile(r"^[a-z]{2,3}(-[A-Za-z0-9]{2,8})?$")  # en-US, pt-BR, de
_GL_RE = re.compile(r"^[A-Z]{2}$")  # US
_CEID_RE = re.compile(r"^[A-Z]{2}:[a-z]{2,3}(-[A-Za-z0-9]{2,8})?$")  # US:en
_edition_said = {"bad": False}  # the "edition is not usable" line is written once


def edition() -> dict:
    """{hl, gl, ceid} for every feed address: config.json's google_news.edition when all three are valid, else the built-in
    en-US one (one log line says so when a set value was unusable). Read from settings.config at the moment of use. Never raises."""
    block = (getattr(settings, "config", None) or {}).get("google_news")
    raw = block.get("edition") if isinstance(block, dict) else None
    if not isinstance(raw, dict) or not any(str(raw.get(k) or "").strip() for k in ("hl", "gl", "ceid")):
        return DEFAULT_EDITION  # nothing chosen at setup
    hl, gl, ceid = (str(raw.get(k) or "").strip() for k in ("hl", "gl", "ceid"))
    if _HL_RE.match(hl) and _GL_RE.match(gl) and _CEID_RE.match(ceid):
        return {"hl": hl, "gl": gl, "ceid": ceid}
    if not _edition_said["bad"]:
        _edition_said["bad"] = True
        log.warning("Google News: config.json google_news.edition is not a valid hl/gl/ceid set; using en-US")
    return DEFAULT_EDITION


def _locale() -> str:
    e = edition()
    return f"hl={e['hl']}&gl={e['gl']}&ceid={e['ceid']}"


def top_url() -> str:
    """The top stories feed."""
    return f"https://{NEWS_HOST}/rss?{_locale()}"


def topic_url(topic_id: str) -> str:
    """A topic or a category feed."""
    return f"https://{NEWS_HOST}/rss/topics/{topic_id}?{_locale()}"


def search_url(query: str) -> str:
    """A search feed; `query` is plain text and is percent-encoded here."""
    return f"https://{NEWS_HOST}/rss/search?q={quote(query)}&{_locale()}"


def search_page_url(query: str) -> str:
    """Where "See more headlines & perspectives" opens when Google gives a group no full-coverage link of its own."""
    return f"https://{NEWS_HOST}/search?q={quote(query)}&{_locale()}"


# Google's fixed sections (name -> topic id): the topic route's allow-list. The card draws the same row from its own copy
# (GN_CATEGORIES in google-news-card.js). The person's own followed topics live in settings.GOOGLE_NEWS_FOLLOW_FILE.
NEWS_CATEGORIES = (
    ("U.S.", "CAAqIggKIhxDQkFTRHdvSkwyMHZNRGxqTjNjd0VnSmxiaWdBUAE"),
    ("World", "CAAqJggKIiBDQkFTRWdvSUwyMHZNRGx1YlY4U0FtVnVHZ0pWVXlnQVAB"),
    ("Local", "CAAqHAgKIhZDQklTQ2pvSWJHOWpZV3hmZGpJb0FBUAE"),
    ("Business", "CAAqJggKIiBDQkFTRWdvSUwyMHZNRGx6TVdZU0FtVnVHZ0pWVXlnQVAB"),
    ("Technology", "CAAqJggKIiBDQkFTRWdvSUwyMHZNRGRqTVhZU0FtVnVHZ0pWVXlnQVAB"),
    ("Entertainment", "CAAqJggKIiBDQkFTRWdvSUwyMHZNREpxYW5RU0FtVnVHZ0pWVXlnQVAB"),
    ("Sports", "CAAqJggKIiBDQkFTRWdvSUwyMHZNRFp1ZEdvU0FtVnVHZ0pWVXlnQVAB"),
    ("Science", "CAAqJggKIiBDQkFTRWdvSUwyMHZNRFp0Y1RjU0FtVnVHZ0pWVXlnQVAB"),
    ("Health", "CAAqIQgKIhtDQkFTRGdvSUwyMHZNR3QwTlRFU0FtVnVLQUFQAQ"),
)

NEWS_LIMIT = 12  # headlines kept from the top stories (the flat "items" list)
NEWS_GROUPS = 12  # story groups kept from one feed
NEWS_RELATED = 6  # related headlines kept per group (the card shows three)
NEWS_FOR_YOU = 16  # story groups in "From your topics"
NEWS_CACHE_S = 300  # five minutes: opening the card twice does not ask Google twice
NEWS_CACHE_MAX = 40  # feed answers kept in memory
NEWS_FETCH_S = 6  # the whole of one feed fetch
NEWS_FEED_MAX_BYTES = 2_000_000  # a feed bigger than this is refused
NEWS_QUERY_MAX = 100  # longest search text
NEWS_FOLLOW_MAX = 50  # entries kept per list of the followed file
NEWS_ITEMS_MAX = (
    100  # items read from one feed and grouped; Google sends about 30 to 100, anything past this is ignored
)
NEWS_RELATED_READ = 20  # grouped headlines read from one item's description
NEWS_CLUSTER_MIN = (
    0.3  # title similarity (shared significant words / all of them) that puts two single stories in one group
)


def _headers() -> dict:
    """What a feed request names itself (features.user_agent(), the same as the calendar feeds) and the edition's language."""
    hl = edition()["hl"]
    return {"User-Agent": features.user_agent(), "Accept-Language": f"{hl},{hl.split('-')[0]};q=0.8"}


_feed_cache: "OrderedDict[str, tuple[float, list]]" = OrderedDict()


class FetchError(Exception):
    """An outbound fetch that was refused or failed; the message is short and safe to show."""


# ===== Reading a feed =====


def _feed_host_ok(url: str) -> bool:
    p = urlparse(url)
    return p.scheme == "https" and (p.hostname or "") == NEWS_HOST and p.port in (None, 443) and not p.username


async def _read_capped(resp: httpx.Response, cap: int) -> bytes:
    body = bytearray()
    async for chunk in resp.aiter_bytes():
        body += chunk
        if len(body) > cap:
            raise FetchError("answer too large")
    return bytes(body)


async def _fetch_feed_bytes(url: str) -> bytes:
    """One feed from news.google.com: redirects are followed only within news.google.com, the whole fetch is time-boxed."""

    async def run() -> bytes:
        target = url
        for _ in range(3):
            if not _feed_host_ok(target):
                raise FetchError("refused a host other than news.google.com")
            async with rt.http_client.stream(
                "GET", target, headers=_headers(), timeout=NEWS_FETCH_S, follow_redirects=False
            ) as r:
                if r.is_redirect:
                    target = urljoin(target, r.headers.get("location", ""))
                    continue
                r.raise_for_status()
                return await _read_capped(r, NEWS_FEED_MAX_BYTES)
        raise FetchError("too many redirects")

    return await asyncio.wait_for(run(), NEWS_FETCH_S)


class _GroupParser(HTMLParser):
    """The grouped headlines in an item's <description>: [{title, url, source}] from its <li><a>...</a><font>...</font></li>,
    and the group's own "full coverage" link when Google gives one."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.items: list[dict] = []
        self.more = ""
        self._href = ""
        self._in_a = False
        self._in_font = False
        self._strong = False
        self._cur: dict | None = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "li":
            self._cur = {"title": "", "url": "", "source": ""}
            self._strong = False
        elif tag == "strong":
            self._strong = True
        elif tag == "a":
            self._in_a = True
            self._href = (a.get("href") or "").strip()
            if self._cur is None:  # a lone <a> with no list: a single-story description
                self._cur = {"title": "", "url": "", "source": ""}
        elif tag == "font":
            self._in_font = True

    def handle_endtag(self, tag):
        if tag == "a":
            self._in_a = False
            if self._cur is not None and not self._cur["url"]:
                self._cur["url"] = self._href
        elif tag == "font":
            self._in_font = False
        elif tag == "li":
            self._flush()

    def handle_data(self, data):
        if self._cur is None:
            return
        if self._in_a:
            self._cur["title"] += data
        elif self._in_font:
            self._cur["source"] += data

    def close(self):
        super().close()
        self._flush()

    def _flush(self):
        c, self._cur = self._cur, None
        if not c:
            return
        title = " ".join(c["title"].split())
        if self._strong:  # "View Full Coverage on Google News" closes Google's group
            if urlparse(c["url"]).scheme == "https":
                self.more = c["url"]
            return
        if title and urlparse(c["url"]).scheme in ("http", "https"):
            self.items.append({"title": title[:200], "url": c["url"], "source": " ".join(c["source"].split())[:60]})


def _iso(pub: str) -> str:
    try:
        d = parsedate_to_datetime(pub)
    except (TypeError, ValueError, IndexError):
        return ""
    if d.tzinfo is None:
        d = d.replace(tzinfo=timezone.utc)
    return d.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _norm(title: str) -> str:
    """The headline's full text for comparing: case folded, punctuation turned to spaces. Python's regex letters are Unicode, so a
    Chinese, Arabic or Russian headline keeps its own letters. A headline of only symbols falls back to its folded text."""
    folded = " ".join(title.casefold().split())
    return " ".join(re.sub(r"[\W_]+", " ", folded).split()) or folded


_STOP = set(
    "the a an and or but of to in on at for from with by as is are was were be been it its this that these those after before "
    "over under into about up down out new news says say said will would can could more most than then they their his her "
    "who what when where why how not no yes vs".split()
)


def _words(title: str) -> set[str]:
    return {w for w in _norm(title).split() if len(w) > 2 and w not in _STOP}


def _similar(a: set[str], b: set[str]) -> bool:
    if not a or not b:
        return False
    shared = len(a & b)
    return shared >= 2 and shared / len(a | b) >= NEWS_CLUSTER_MIN


def _strip_source(title: str, source: str) -> str:
    if source and title.endswith(" - " + source):
        return title[: -len(source) - 3]  # Google appends the paper's name to the headline; the card shows it apart
    return title


def parse_feed(content: bytes) -> list[dict]:
    """[{title, url, source, site, at, related: [...], more}] - story groups, in the feed's own order."""
    refuse_entities(content)
    raw = []
    for n, it in enumerate(ET.fromstring(content).iterfind("./channel/item")):
        if n >= NEWS_ITEMS_MAX:
            break
        url = (it.findtext("link") or "").strip()
        if urlparse(url).scheme not in ("http", "https"):
            continue
        src_el = it.find("source")
        source = " ".join((src_el.text or "").split()) if src_el is not None else ""
        site = (src_el.get("url") or "").strip() if src_el is not None else ""
        title = _strip_source(" ".join((it.findtext("title") or "").split()), source)
        if not title:
            continue
        gp = _GroupParser()
        try:
            gp.feed(it.findtext("description") or "")
            gp.close()
        except (AssertionError, ValueError):  # a broken description only loses its group
            gp.items = []
        own = _norm(title)
        related = []
        seen = {own}
        for r in gp.items[:NEWS_RELATED_READ]:
            n = _norm(_strip_source(r["title"], r["source"]))
            if n in seen:
                continue
            seen.add(n)
            related.append(
                {"title": _strip_source(r["title"], r["source"]), "url": r["url"], "source": r["source"], "at": ""}
            )
        raw.append(
            {
                "title": title[:200],
                "url": url,
                "source": source[:60],
                "site": site[:200],
                "at": _iso(it.findtext("pubDate") or ""),
                "when": (it.findtext("pubDate") or "")[:31],
                "related": related,
                "more": gp.more,
            }
        )
    return cluster(raw)


def cluster(raw: list[dict]) -> list[dict]:
    """Google's own groups first; single stories grouped by title similarity; a story already shown as a related headline is
    not shown again as a group of its own."""
    groups: list[dict] = []
    shown: set[str] = set()
    singles: list[dict] = []
    for item in raw:
        n = _norm(item["title"])
        if n in shown:
            continue
        if item["related"]:
            groups.append(item)
            shown.add(n)
            shown.update(_norm(r["title"]) for r in item["related"])
        else:
            singles.append(item)
    for item in singles:
        n = _norm(item["title"])
        if n in shown:
            continue
        words = _words(item["title"])
        home = next((g for g in groups if g.get("_single") and _similar(words, g["_words"])), None)
        if home is not None:
            home["related"].append({k: item[k] for k in ("title", "url", "source", "at")})
            home["_words"] |= words
        else:
            item["_single"] = True
            item["_words"] = words
            groups.append(item)
        shown.add(n)
    out = []
    order = {id(item): i for i, item in enumerate(raw)}
    for g in sorted(groups, key=lambda g: order[id(g)]):  # the feed's own order (Google ranks it)
        g.pop("_single", None)
        g.pop("_words", None)
        g["related"] = g["related"][:NEWS_RELATED]
        if not g["more"]:
            g["more"] = search_page_url(g["title"][:NEWS_QUERY_MAX])
        out.append(g)
        if len(out) >= NEWS_GROUPS:
            break
    return out


async def load_feed(url: str) -> tuple[list[dict], str]:
    """(groups, reason). Cached NEWS_CACHE_S; on a failure the last good answer is kept, else ([], a short reason)."""
    hit = _feed_cache.get(url)
    now = time.time()
    if hit and now - hit[0] < NEWS_CACHE_S:
        return hit[1], ""
    try:
        groups = await asyncio.to_thread(parse_feed, await _fetch_feed_bytes(url))  # off the event loop
    except (httpx.HTTPError, ET.ParseError, ValueError, FetchError, asyncio.TimeoutError, OSError) as e:
        warn_once(log, "google news fetch", e)
        if hit:
            return hit[1], ""
        return [], "Google News could not be reached right now."
    _feed_cache[url] = (now, groups)
    _feed_cache.move_to_end(url)
    while len(_feed_cache) > NEWS_CACHE_MAX:
        _feed_cache.popitem(last=False)
    return groups, ""


_fallback_said: set[tuple[str, bool]] = set()  # (topic id, search found stories) already written to the log


def _fallback_note(topic_id: str, name: str, found: bool) -> None:
    """One plain log line per followed topic (and per outcome) when its own feed is empty and its name is searched instead."""
    if (topic_id, found) in _fallback_said:
        return
    _fallback_said.add((topic_id, found))
    if found:
        log.warning(
            'Google News topic feed for %s (%s) had no stories; showing a search for "%s" instead', name, topic_id, name
        )
    else:
        log.warning(
            'Google News topic feed for %s (%s) had no stories, and a search for "%s" found none either',
            name,
            topic_id,
            name,
        )


SEARCH_ID_PREFIX = (
    "search-"  # the handle given to a followed entry that has no Google id; Google's own ids start "CAAq"
)


def search_id(name: str) -> str:
    """A stable handle for a followed entry without a Google id, so the card can ask for it by id like any other: "search-"
    and 16 hex digits of the name's hash (it matches _ID_RE). It is never written to the followed file."""
    return SEARCH_ID_PREFIX + hashlib.sha256(name.casefold().encode("utf-8")).hexdigest()[:16]


def _is_search_id(topic_id: str) -> bool:
    return topic_id.startswith(SEARCH_ID_PREFIX)


async def load_topic(topic_id: str, name: str = "") -> tuple[list[dict], str]:
    """A topic feed. Google's /rss/topics/<id> answers some followed topics (people, teams, places) with an empty channel, so when a
    FOLLOWED topic's own feed has no stories (or fails), the same topic is read as a quoted search for its name in the followed file:
    /rss/search?q="<name>". Both answers are cached under their own address by load_feed, so a request never fetches twice inside
    the cache time. name = '' (the categories) means no fallback. A followed entry with no Google id (its handle is search_id())
    goes straight to the quoted name search: there is no topic feed to try first."""
    if name and _is_search_id(topic_id):
        return await load_feed(search_url(f'"{name}"'))
    groups, reason = await load_feed(topic_url(topic_id))
    if groups or not name:
        return groups, reason
    found, found_reason = await load_feed(search_url(f'"{name}"'))
    _fallback_note(topic_id, name, bool(found))
    return (found, "") if found else ([], found_reason or reason)


def _answer(groups: list[dict], reason: str, **extra) -> dict:
    if not groups:
        return {"ok": False, "groups": [], "reason": reason or "No stories right now.", **extra}
    return {"ok": True, "groups": groups, **extra}


# ===== The followed list (the person's own file) =====

_ID_RE = re.compile(r"^[A-Za-z0-9_-]{10,120}$")
_SITE_RE = re.compile(r"^(?=.{3,100}$)([a-z0-9-]+\.)+[a-z]{2,}$")


def _name(v) -> str:
    return " ".join(str(v or "").split())[:60]


def _follow_skip(where: str, entry) -> None:
    log.warning("Google News followed file: skipped a bad entry in %s: %.80r", where, entry)


def _follow_list(raw: dict, key: str) -> list:
    v = raw.get(key)
    if v is None:
        return []
    if not isinstance(v, list):
        log.warning("Google News followed file: %s should be a list; it is left out", key)
        return []
    return v


_NO_FILE = object()  # read_json's answer when the followed file is missing or not valid JSON
_follow_problem = {"said": ""}  # the file problem last written to the log, so a request per tab does not repeat it


def _follow_file_note(problem: str) -> None:
    """One plain log line when the followed file goes missing or stops being valid JSON (again once it is fixed and breaks anew)."""
    if problem and problem != _follow_problem["said"]:
        log.warning(
            "Google News followed file %s is %s; Following is empty until it is fixed",
            settings.GOOGLE_NEWS_FOLLOW_FILE,
            problem,
        )
    _follow_problem["said"] = problem


def load_follow() -> dict:
    """The followed file, checked entry by entry: {topics: [{name, id}], local: [{name, id}], sources: [{name, site}],
    searches: [text]}. A topic or local entry may have no id in the file ({"name"} only): it is handed on with a
    search_id(name) handle and read as a name search. An id that is present but not a Google id is a bad entry. A missing or broken file gives empty lists; a bad entry (or a list that is not a list) is skipped with a
    note in the server log and everything else keeps working. Never raises."""
    raw = read_json(settings.GOOGLE_NEWS_FOLLOW_FILE, _NO_FILE)
    if raw is _NO_FILE:  # read_json gives the default for both cases; tell them apart for the log line
        _follow_file_note("not valid JSON" if os.path.exists(settings.GOOGLE_NEWS_FOLLOW_FILE) else "missing")
        raw = {}
    else:
        _follow_file_note("")
    if not isinstance(raw, dict):
        log.warning("Google News followed file is not a JSON object; no followed topics")
        raw = {}

    def topics(key):
        out = []
        for t in _follow_list(raw, key):
            tid = t.get("id") if isinstance(t, dict) else None
            nm = _name(t.get("name")) if isinstance(t, dict) else ""
            if nm and (tid is None or (isinstance(tid, str) and not tid.strip())):
                out.append({"name": nm, "id": search_id(nm)})  # no Google id: found by a name search
            elif nm and isinstance(tid, str) and _ID_RE.match(tid):
                out.append({"name": nm, "id": tid})
            else:
                _follow_skip(key, t)
        return out[:NEWS_FOLLOW_MAX]

    sources = []
    for s in _follow_list(raw, "sources"):
        site = str(s.get("site") or "").strip().lower() if isinstance(s, dict) else ""
        if isinstance(s, dict) and _name(s.get("name")) and _SITE_RE.match(site):
            sources.append({"name": _name(s.get("name")), "site": site})
        else:
            _follow_skip("sources", s)
    searches = []
    for q in _follow_list(raw, "searches"):
        if isinstance(q, str) and q.strip():
            searches.append(" ".join(q.split())[:NEWS_QUERY_MAX])
        else:
            _follow_skip("searches", q)
    return {
        "topics": topics("topics"),
        "local": topics("local"),
        "sources": sources[:NEWS_FOLLOW_MAX],
        "searches": searches[:NEWS_FOLLOW_MAX],
    }


def _known_topic(topic_id: str, follow: dict) -> str:
    """The name of a topic id the card may ask for (a category or a followed topic), else ''."""
    for name, tid in NEWS_CATEGORIES:
        if tid == topic_id:
            return name
    for t in follow["topics"] + follow["local"]:
        if t["id"] == topic_id:
            return t["name"]
    return ""


def merge_for_you(per_topic: list[tuple[str, list[dict]]]) -> list[dict]:
    """The newest stories of every followed topic in one list: de-duplicated by link and by headline, newest first."""
    seen: set[str] = set()
    out = []
    for name, groups in per_topic:
        for g in groups:
            keys = {g["url"], _norm(g["title"])}
            if keys & seen:
                continue
            seen |= keys
            out.append({**g, "topic": name})
    out.sort(key=lambda g: g["at"] or "", reverse=True)
    return out[:NEWS_FOR_YOU]


# ===== Routes =====


GOOGLE_OFF = {"ok": False, "groups": [], "reason": "Google is switched off."}  # features.py: the google group is false


@router.get("/news/google")
async def google_news(request: Request):
    """The top stories: story groups, and the flat headline list the card used before ("items")."""
    if not same_origin_local(request):
        return Response(status_code=403)
    if not features.enabled("google"):
        return GOOGLE_OFF
    groups, reason = await load_feed(top_url())
    items = [
        {"title": g["title"], "source": g["source"], "url": g["url"], "when": g["when"]} for g in groups[:NEWS_LIMIT]
    ]
    return _answer(groups, reason, items=items)


@router.get("/news/google/following")
async def google_news_following(request: Request):
    """What the Following page shows: the followed file (the category row is built into the card, google-news-card.js)."""
    if not same_origin_local(request):
        return Response(status_code=403)
    if not features.enabled("google"):
        return GOOGLE_OFF
    return {"ok": True, **load_follow()}


@router.get("/news/google/foryou")
async def google_news_for_you(request: Request):
    """The "From your topics" tab: the followed topics and local places merged, newest first. Never called Google's own picks."""
    if not same_origin_local(request):
        return Response(status_code=403)
    if not features.enabled("google"):
        return GOOGLE_OFF
    follow = load_follow()
    topics = follow["topics"] + follow["local"]
    if not topics:
        return _answer([], "No followed topics yet. Add some to the followed file.")
    answers = await asyncio.gather(*(load_topic(t["id"], t["name"]) for t in topics))
    merged = merge_for_you([(t["name"], groups) for t, (groups, _r) in zip(topics, answers)])
    return _answer(merged, "Google News could not be reached right now.")


@router.get("/news/google/topic/{topic_id}")
async def google_news_topic(topic_id: str, request: Request):
    """A category or a followed topic, by its Google topic id (only ids the card knows are asked for)."""
    if not same_origin_local(request):
        return Response(status_code=403)
    if not features.enabled("google"):
        return GOOGLE_OFF
    follow = load_follow()
    name = _known_topic(topic_id, follow) if _ID_RE.match(topic_id) else ""
    if not name:
        return {"ok": False, "groups": [], "reason": "That topic is not in the list."}
    followed = next((t["name"] for t in follow["topics"] + follow["local"] if t["id"] == topic_id), "")
    groups, reason = await load_topic(topic_id, followed)  # a category (not followed) gets no fallback
    return _answer(groups, reason, name=name)


@router.get("/news/google/search")
async def google_news_search(request: Request, q: str = "", site: str = ""):
    """A search (a saved search), or a followed source: site=<domain> searches site:<domain> and keeps only stories whose own
    source link is that domain."""
    if not same_origin_local(request):
        return Response(status_code=403)
    if not features.enabled("google"):
        return GOOGLE_OFF
    site = site.strip().lower()
    if site and not _SITE_RE.match(site):
        return {"ok": False, "groups": [], "reason": "That source is not a web address."}
    query = " ".join(q.split())[:NEWS_QUERY_MAX] or (f"site:{site}" if site else "")
    if not query:
        return {"ok": False, "groups": [], "reason": "Nothing to search for."}
    groups, reason = await load_feed(search_url(query))
    if site:
        groups = [g for g in groups if _site_matches(g.get("site", ""), site)]
        reason = reason or "No stories from this source right now."
    return _answer(groups, reason)


def _site_matches(source_url: str, site: str) -> bool:
    host = (urlparse(source_url).hostname or "").lower()
    return host == site or host.endswith("." + site)
