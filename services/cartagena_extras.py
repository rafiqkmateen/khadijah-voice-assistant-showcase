"""Depth-only local sources for the on-demand local news card (Guide 13.7, 17-OCT-26 rework):

- The newspaper pages named in config.json "local_digest_papers" (settings.LOCAL_DIGEST_PAPERS, {slot: {"url",
  "href_regex"}}), in their saved order: no RSS, so each is read like a page a visitor sees, in the shared debug
  Chrome -- the same pattern services/cinema.py uses for its cinema page (13.8). No page's DOM is relied on by CSS
  class: article links are found by their own URL shape instead, so a site redesign yields fewer (or no) links,
  never a wrong one. No paper is named in this file. With none of the older names saved, the card
  shows the newspapers chosen at Setup ("local_rss" and "local_sources"), each under its own name.
- A weekly list of places outside the centre, from the city's page in the Wikivoyage travel guide
  (services/travel_guide.py: a plain request, no browser), refreshed far less often than the rest of the digest
  because it barely changes day to day. It is in English as written, so it is not translated.

Every headline here goes through the same pico-y-placa/traffic filter and the same Haiku translation step as the
Google News sweep in cartagena_digest.py (is_routine_traffic(), translate_headlines()) -- nothing new is invented.

None of this is read by get_digest_data() or the WhatsApp morning brief (services/briefing.py): it is merged into
the card's own response in services/digest.py, after the fast, keyless data those two use. A source that cannot be
read comes back as an empty list rather than holding up the other one, the activities list, or the rest of the card.
"""

import asyncio
import inspect
import logging
import time

import httpx
from playwright import async_api

import features
from services import chrome_debug, travel_guide
from services.cartagena_digest import (
    cut_at_word,
    get_el_bolivarense_links,
    is_routine_traffic,
    is_stale_event,
    translate_pairs,
)
import settings
from util.logutil import warn_once

log = logging.getLogger("assistant.cartagena_extras")
KEPT_MAX_SECONDS = 2 * 60 * 60  # how long after its own last good read a list is still shown
# What the card says under "Beyond El Centro" when the last read gave no list (R-CTG-23).
ACTIVITIES_DENIED = "The travel guide refused the read, so there is no new activities list."
ACTIVITIES_UNREAD = "The travel guide with the activities could not be read."
ACTIVITIES_NO_PAGE = "The travel guide has no page for your city."
ACTIVITIES_NONE = "The travel guide lists no activities outside the city center."
ACTIVITIES_READING = "The activities are still being read. Open this card again in a minute."
ACTIVITIES_KEPT = " The list shown is from an earlier read."
PAGE_TITLE_LIMIT = 200  # a newspaper page's headline is cut to this many characters, at a word
SETUP_PAPERS_MAX = 3  # Setup's newspapers on the card, feeds and pages together

# Runs in the page: every distinct link whose address matches the site's own article-URL shape, with its visible
# text as the headline. No CSS class is named here -- unlike EXTRACT_JS in services/cinema.py, which can because
# a cinema's seat booking depends on a fixed structure, a news site's markup is free to change at any time.
#
# One paper's article-URL shape (a trailing run of digits) also matched its "related topic" tag links (a person's
# or place's name, sitting in a sidebar on the same page) -- found live, 17-OCT-26: the card was showing names as
# if they were headlines. Another paper's URL shape is tighter (it requires a full date in the path) and was never
# affected. Rather than chase one site's exact markup -- which is exactly what the URL-shape approach above is
# trying to avoid -- a word-count floor is applied to every paper: a real headline is a sentence (8 words and up
# in every example seen so far), a tag link is a short name or phrase.
LINK_EXTRACT_JS = r"""
(hrefPattern) => {
    const re = new RegExp(hrefPattern);
    const seen = new Set();
    const out = [];
    for (const a of document.querySelectorAll('a[href]')) {
        const href = a.href;
        if (!re.test(href) || seen.has(href)) continue;
        const text = (a.textContent || '').replace(/\s+/g, ' ').trim();
        if (text.length < 12 || text.split(' ').length < 6) continue; // 6 words: below a real headline, above a tag link
        seen.add(href);
        out.push({ text, href }); // the href is the article's own real link (17-OCT-26 local news links rework)
    }
    return out;
}
"""

_news_cache = {"t": 0.0, "data": None, "read": {}}  # "read": when each list was itself last read
_activities_cache = {"t": 0.0, "data": None, "ttl": 0.0, "note": "", "page": "",
                     "wanted": None}
_news_lock = asyncio.Lock()
_activities_lock = asyncio.Lock()


_debug_tab = chrome_debug.new_tab


async def _read_links(url, href_pattern, limit):
    """{"title": ..., "url": ...} for each headline (translated) from one page's own links matching href_pattern,
    or [] on any failure -- a read failure here must never take the rest of the card down with it. [] without a read
    when the page or its pattern is not set (config.json "local_digest_papers")."""
    if not url or not href_pattern:
        return []
    try:
        with chrome_debug.in_use():
            status = await asyncio.to_thread(chrome_debug.ensure_running)
            if status not in ("running", "started"):
                return []
            async with _debug_tab() as page:
                await page.goto(url, wait_until="domcontentloaded", timeout=30000)
                await page.wait_for_timeout(1500)  # the list settles a moment after load (services/cinema.py)
                items = await page.evaluate(LINK_EXTRACT_JS, href_pattern)
    except (async_api.Error, OSError, asyncio.TimeoutError) as e:
        warn_once(log, f"Local extras read ({url})", e)
        return []
    picked = []
    for it in items:
        text = it.get("text")
        if text and not is_routine_traffic(text) and not is_stale_event(text):  # judged whole
            picked.append((cut_at_word(text, PAGE_TITLE_LIMIT), it["href"]))
    picked = picked[:limit]
    if not picked:
        return []
    return await asyncio.to_thread(lambda: [{"title": en, "url": u} for en, u in translate_pairs(picked)])


async def _paper(slot):
    """One newspaper page of config.json "local_digest_papers" (settings.LOCAL_DIGEST_PAPERS), read at call time."""
    page = settings.LOCAL_DIGEST_PAPERS.get(slot) or {}
    return await _read_links(page.get("url", ""), page.get("href_regex", ""), settings.CARTAGENA_EXTRAS_LIMIT)


FIRST_FEED = "el_bolivarense"  # the card's key for the first local feed's list (the slot name the settings use)


def _has_older_names():
    """True when the settings hold an older name that says what the card reads; such a card stays
    as it was. The list of cartagena_digest.py, kept here too: an older copy of that file, without
    it, may be the one that is loaded."""
    return bool(
        settings.LOCAL_DIGEST_POINT is not None
        or any(settings.LOCAL_DIGEST_SEARCHES.values())
        or settings.LOCAL_DIGEST_PAPERS
        or settings.LOCAL_DIGEST_ACTIVITIES_URL
        or settings.LOCAL_DIGEST_EDITION != settings.LOCAL_DIGEST_EDITION_DEFAULT
    )


def _feed_links(limit, index):
    """The headlines of "local_rss" feed `index`. An older copy of cartagena_digest.py can read
    the first feed only: with it the others are empty."""
    try:
        inspect.signature(get_el_bolivarense_links).bind(limit, index)
    except TypeError as e:
        if index:
            warn_once(log, "a newspaper's feed (an older copy of the reader is loaded)", e)
            return []
        return get_el_bolivarense_links(limit)
    return get_el_bolivarense_links(limit, index)


def _setup_reads():
    """[(name, the read of its list)] for the newspapers chosen at Setup; None with none saved.

    Three count, as on the installer's card: the feeds of "local_rss", then the pages of
    "local_sources" in the places left. A feed kept off the card ("on_card" false) has its place
    but is not shown.
    """
    saved = features.local_extras_config()
    feeds = saved["rss"][:SETUP_PAPERS_MAX]
    pages = saved["sources"][:SETUP_PAPERS_MAX - len(feeds)]
    if not feeds and not pages:
        return None
    most = settings.CARTAGENA_EXTRAS_LIMIT
    reads = [(feed["name"], asyncio.to_thread(_feed_links, min(feed["limit"], most), index))
             for index, feed in enumerate(feeds) if feed["on_card"]]
    reads += [(page["name"], _read_links(page["url"], page["href_regex"],
                                         min(page["limit"], most))) for page in pages]
    names = [name for name, _ in reads]
    keyed = []
    for place, (name, read) in enumerate(reads):
        before = names[:place].count(name)  # a second newspaper of one name has its own key
        keyed.append((f"{name} ({before + 1})" if before else name, read))
    return keyed


def _reads():
    """[(the card's key, the read of its list)], in the order shown: the first feed and the pages
    of LOCAL_DIGEST_PAPERS; with no older name saved, Setup's newspapers when it chose any."""
    chosen = None if _has_older_names() else _setup_reads()
    if chosen is not None:
        return chosen
    return [(FIRST_FEED, asyncio.to_thread(get_el_bolivarense_links)),
            *((slot, _paper(slot)) for slot in settings.LOCAL_DIGEST_PAPERS)]


async def get_extra_news():
    """{FIRST_FEED: [...], <each slot of LOCAL_DIGEST_PAPERS, in its saved order>: [...]}, or with
    no older name saved {<each newspaper chosen at Setup, by name>: [...]} (_reads), each a list
    of {"title", "url"} (17-OCT-26 local news links rework; "url" is "" for the rare item with no
    link of its own), cached LOCAL_EXTRAS_CACHE_SECONDS. Never raises.
    A source that could not be read this time keeps showing its last good list rather than
    going blank, for two hours at most after that list was read (R-CTG-14).
    The first list is cartagena_digest.py's own first RSS feed read a second time here
    with its links kept -- get_digest_data() reads it itself for its alerts and the voice context, which only ever
    need the plain text, so one read must not depend on the other's cache.

    A feed behind a bot check (a JS challenge that blocks the plain RSS read and stalls a real browser load) is not
    read here: getting past that would mean building a bot-detection bypass, which this project does not do."""
    async with _news_lock:
        if _news_cache["data"] and time.time() - _news_cache["t"] < settings.LOCAL_EXTRAS_CACHE_SECONDS:
            return _current_lists(_news_cache["data"], _read_times())
        reads = _reads()
        keys = [key for key, _ in reads]
        try:
            found = await asyncio.wait_for(
                asyncio.gather(*(read for _, read in reads)),
                settings.LOCAL_EXTRAS_TIMEOUT_SECONDS * 2,
            )
        except asyncio.TimeoutError as e:
            warn_once(log, "Local news extras read (timed out)", e)
            found = [[] for _ in keys]
        old, times, now = _news_cache["data"] or {}, _read_times(), time.time()
        times.update({key: now for key, new in zip(keys, found) if new})
        data = {key: new or old.get(key, []) for key, new in zip(keys, found)}
        if any(found):
            _news_cache.update(t=now, data=data, read=times)
        return _current_lists(data, times)


def _read_times():
    """When each kept list was itself last read; one with no time of its own has the cache's."""
    read = _news_cache.get("read", {})
    return {key: read.get(key, _news_cache["t"]) for key in _news_cache["data"] or {}}


def _current_lists(data, times):
    """The newspaper lists without the items whose day has passed (a kept list is judged again);
    a list last read over KEPT_MAX_SECONDS ago is empty."""
    ended = {k for k in data if time.time() - times.get(k, 0) > KEPT_MAX_SECONDS}
    return {k: [i for i in v if k not in ended and not is_stale_event(i["title"])]
            for k, v in data.items()}


async def _read_activities():
    """The list, [] when the guide lists nothing that fits, or None when it could not be read; a
    refusal or a missing page leaves its own words in the cache's "why"."""
    try:
        found = await asyncio.to_thread(travel_guide.read, settings.CARTAGENA_EXTRAS_LIMIT)
    except travel_guide.Refused as e:
        log.warning("Local activities read: %s", e)
        _activities_cache["why"] = ACTIVITIES_DENIED
        return None
    except travel_guide.NoPage:
        log.warning("Local activities read: the travel guide has no page for the saved city")
        _activities_cache["why"] = ACTIVITIES_NO_PAGE
        return None
    except (httpx.HTTPError, ValueError, LookupError, TypeError, AttributeError) as e:
        warn_once(log, "Local activities read", e)
        return None  # None (not []): an older list is kept over a passing failure
    if found["items"]:
        _activities_cache["page"] = found["page_url"]
    return found["items"]


def activities_note():
    """Why get_activities() has no list, or an older one; "" after a good read or with no page."""
    return _activities_cache.get("note", "") if settings.LOCAL_DIGEST_ACTIVITIES_URL else ""


def activities_credit():
    """What is owed for showing the list: the guide's page and its licence; None with no list."""
    page = _activities_cache.get("page")
    if not (settings.LOCAL_DIGEST_ACTIVITIES_URL and _activities_cache["data"] and page):
        return None
    return {"page_url": page, "license": travel_guide.LICENSE,
            "license_url": travel_guide.LICENSE_URL}


def activities_held():
    """The list kept from before (or []) and the words for a card that does not wait."""
    if not settings.LOCAL_DIGEST_ACTIVITIES_URL:
        return [], ""
    kept = _activities_cache["data"] or []
    return kept, ACTIVITIES_READING + (ACTIVITIES_KEPT if kept else "")


async def get_activities():
    """Places to go beyond the historic centre (beaches, islands, a mud volcano and the like), read
    from the city's travel guide page (services/travel_guide.py) and refreshed about once a week
    (LOCAL_ACTIVITIES_CACHE_SECONDS) -- a separate, much longer-lived cache than the rest of the digest,
    because this content barely changes day to day. A failed or empty read keeps the last good list (or []) and is
    tried again after LOCAL_ACTIVITIES_RETRY_SECONDS, never held for the week;
    activities_note() says why. [] when nothing matching has ever
    been found, and [] without a read when config.json "local_digest_activities" has no "url": with one the
    list is wanted, though only an address of the guide itself is read."""
    if not settings.LOCAL_DIGEST_ACTIVITIES_URL:
        return []
    async with _activities_lock:
        cache = _activities_cache
        try:
            wanted = travel_guide.wanted()
        except Exception as e:  # the read below fails on it too, and says so on the card
            warn_once(log, "Local activities read (the saved place)", e)
            wanted = cache.get("wanted")
        if cache.get("wanted") != wanted:  # another city or page: the old list is not its own
            cache.update(t=0.0, data=None, ttl=0.0, note="", page="", wanted=wanted)
        if cache["data"] is not None and time.time() - cache["t"] < cache["ttl"]:
            return cache["data"]
        cache["why"] = ""
        try:
            data = await asyncio.wait_for(_read_activities(), settings.CARTAGENA_ACTIVITIES_TIMEOUT_SECONDS)
        except Exception as e:  # its time is up, or any fault: an extra never takes the card down
            warn_once(log, "Local activities read (timed out or failed)", e)
            data = None
        if data:
            cache.update(t=time.time(), data=data, ttl=settings.LOCAL_ACTIVITIES_CACHE_SECONDS,
                         note="")
        else:
            why = cache["why"] or (ACTIVITIES_UNREAD if data is None else ACTIVITIES_NONE)
            cache["note"] = why + (ACTIVITIES_KEPT if cache["data"] else "")
            cache.update(t=time.time(), data=cache["data"] or [], ttl=settings.LOCAL_ACTIVITIES_RETRY_SECONDS)
        return cache["data"]
