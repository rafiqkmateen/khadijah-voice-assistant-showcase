"""Depth-only local sources for the on-demand local news card (Guide 13.7, 17-OCT-26 rework):

- The newspaper pages named in config.json "local_digest_papers" (settings.LOCAL_DIGEST_PAPERS, {slot: {"url",
  "href_regex"}}), in their saved order: no RSS, so each is read like a page a visitor sees, in the shared debug
  Chrome -- the same pattern services/cinema.py uses for its cinema page (13.8). No page's DOM is relied on by CSS
  class: article links are found by their own URL shape instead, so a site redesign yields fewer (or no) links,
  never a wrong one. No paper is named in this file.
- A weekly activities list (horseback riding, ATV, eco-park and the like), read the same way from a real
  tour-booking listings page, refreshed far less often than the rest of the digest because it barely changes day
  to day.

Every headline here goes through the same pico-y-placa/traffic filter and the same Haiku translation step as the
Google News sweep in cartagena_digest.py (is_routine_traffic(), translate_headlines()) -- nothing new is invented
for either.

None of this is read by get_digest_data() or the WhatsApp morning brief (services/briefing.py): it is merged into
the card's own response in services/digest.py, after the fast, keyless data those two use. A source that cannot be
read comes back as an empty list rather than holding up the other one, the activities list, or the rest of the card.
"""

import asyncio
import contextlib
import logging
import time

from playwright import async_api

from services import chrome_debug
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
PAGE_SETTLE_MS = 2000  # a short wait after the activities page loads, before it is read
KEPT_MAX_SECONDS = 2 * 60 * 60  # how long after its own last good read a list is still shown
PAGE_TITLE_LIMIT = 200  # a newspaper page's headline is cut to this many characters, at a word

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

# Runs in the activities page: every heading/link/span of plausible headline length, deduped. Filtered afterwards
# in Python by LOCAL_DIGEST_ACTIVITIES_KEYWORDS, so a page redesign yields an empty list, never a made-up activity.
# Most of a tour's name sits inside an <a> (or inside something an <a> wraps), so its real booking-page link rides
# along as href when there is one (17-OCT-26 local news links rework); a heading or span with no link of its
# own comes back with href: '' and stays plain text.
ACTIVITIES_EXTRACT_JS = r"""
() => {
    // Keyed by exact text so a later duplicate can still fill in an href: a plain Set (first-seen-wins) found live,
    // 17-OCT-26, locked in href '' forever for almost every tour -- the title text is usually wrapped in a plain
    // <div>/<h4> ahead of the real, linked <a>/<span> copy in document order, so the Set version threw the linked
    // copy away before Python ever saw it. The Python-side dedupe below still handles prefix-style duplicates
    // (the same title with extra text tacked on); this only fixes exact-text duplicates.
    const byText = new Map(); // text -> href ('' until a linked duplicate is seen)
    for (const e of document.querySelectorAll('h1,h2,h3,h4,a,span,div')) {
        const text = (e.textContent || '').replace(/\s+/g, ' ').trim();
        if (text.length <= 8 || text.length >= 120) continue;
        const link = e.tagName === 'A' ? e : e.closest('a');
        const href = link ? link.href : '';
        const existing = byText.get(text);
        if (existing === undefined || (href && !existing)) byText.set(text, href);
    }
    return Array.from(byText, ([text, href]) => ({ text, href }));
}
"""

_news_cache = {"t": 0.0, "data": None, "read": {}}  # "read": when each list was itself last read
_activities_cache = {"t": 0.0, "data": None, "ttl": 0.0}
_news_lock = asyncio.Lock()
_activities_lock = asyncio.Lock()


@contextlib.asynccontextmanager
async def _debug_tab():
    """A new tab in the shared debug Chrome, closed again on the way out -- same shape as services/cinema.py's
    debug_chrome_tab(), kept separate here since the two modules otherwise share nothing."""
    async with async_api.async_playwright() as pw:
        browser = await chrome_debug.connect(pw)
        context = browser.contexts[0] if browser.contexts else await browser.new_context()
        page = await context.new_page()
        try:
            yield page
        finally:
            with contextlib.suppress(async_api.Error):
                await page.close()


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
        warn_once(log, f"Cartagena extras read ({url})", e)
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


async def get_extra_news():
    """{FIRST_FEED: [...], <each slot of LOCAL_DIGEST_PAPERS, in its saved order>: [...]}, each a list of {"title",
    "url"} (17-OCT-26 local news links rework; "url" is "" for the rare item with no link of its own), cached
    LOCAL_EXTRAS_CACHE_SECONDS. Never raises. A source that could not be read this time keeps showing its last good
    list rather than going blank, for two hours at most after that list was read (R-CTG-14).
    The first list is cartagena_digest.py's own first RSS feed read a second time here
    with its links kept -- get_digest_data() reads it itself for its alerts and the voice context, which only ever
    need the plain text, so one read must not depend on the other's cache.

    A feed behind a bot check (a JS challenge that blocks the plain RSS read and stalls a real browser load) is not
    read here: getting past that would mean building a bot-detection bypass, which this project does not do."""
    async with _news_lock:
        if _news_cache["data"] and time.time() - _news_cache["t"] < settings.LOCAL_EXTRAS_CACHE_SECONDS:
            return _current_lists(_news_cache["data"], _read_times())
        slots = list(settings.LOCAL_DIGEST_PAPERS)
        try:
            found = await asyncio.wait_for(
                asyncio.gather(asyncio.to_thread(get_el_bolivarense_links), *(_paper(slot) for slot in slots)),
                settings.LOCAL_EXTRAS_TIMEOUT_SECONDS * 2,
            )
        except asyncio.TimeoutError as e:
            warn_once(log, "Local news extras read (timed out)", e)
            found = [[] for _ in range(len(slots) + 1)]
        old, times, now = _news_cache["data"] or {}, _read_times(), time.time()
        times.update({key: now for key, new in zip([FIRST_FEED, *slots], found) if new})
        data = {key: new or old.get(key, []) for key, new in zip([FIRST_FEED, *slots], found)}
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
    try:
        with chrome_debug.in_use():
            status = await asyncio.to_thread(chrome_debug.ensure_running)
            if status not in ("running", "started"):
                return []
            async with _debug_tab() as page:
                await page.goto(settings.LOCAL_DIGEST_ACTIVITIES_URL, wait_until="domcontentloaded", timeout=30000)
                await page.wait_for_timeout(PAGE_SETTLE_MS)
                items = await page.evaluate(ACTIVITIES_EXTRACT_JS)
    except (async_api.Error, OSError, asyncio.TimeoutError) as e:
        warn_once(log, "Cartagena activities read", e)
        return None  # None (not []): keep the old list rather than showing an empty one over a transient failure
    # A tour's name often sits in two nested elements that both match the selector above, one with extra text
    # tacked on the end (an "Opens in new tab" accessibility hint, or the same name repeated) -- found live,
    # 17-OCT-26, as the same tour appearing twice in the card. An exact-text match doesn't catch that, so a
    # candidate whose text is a prefix extension of one already picked (or vice versa) is treated as the same
    # tour, keeping whichever text is shorter -- the plain one, never the one with extra text stuck on it.
    keywords = settings.LOCAL_DIGEST_ACTIVITIES_KEYWORDS
    picked = []  # [(text, href), ...]
    for it in items:
        t, href = it["text"], it.get("href") or ""
        low = t.lower()
        if not any(k in low for k in keywords):
            continue
        dup_at = next(
            (
                i
                for i, (p, _) in enumerate(picked)
                if low == p.lower() or low.startswith(p.lower()) or p.lower().startswith(low)
            ),
            None,
        )
        if dup_at is not None:
            # Keep the shorter text either way, but a duplicate with a real href always wins the link -- the card's
            # own text (no <a> ancestor) is often the first copy seen, locking in href '' forever unless a later,
            # linked duplicate (the <a> or the <span> it wraps) is allowed to fill it in. Found live, 17-OCT-26:
            # every "Beyond El Centro" item rendered as plain text because of this.
            cur_text, cur_href = picked[dup_at]
            new_text = t[:160] if len(t) < len(cur_text) else cur_text
            new_href = href if (href and not cur_href) else cur_href
            picked[dup_at] = (new_text, new_href)
            continue
        picked.append((t[:160], href))
        if len(picked) >= settings.CARTAGENA_EXTRAS_LIMIT:
            break
    if not picked:
        return []
    return await asyncio.to_thread(lambda: [{"title": en, "url": u} for en, u in translate_pairs(picked)])


async def get_activities():
    """Real Cartagena activities beyond the historic centre (horseback riding, ATV, eco-park and the like), read
    from a real tour-booking listings page (LOCAL_DIGEST_ACTIVITIES_URL) and refreshed about once a week
    (LOCAL_ACTIVITIES_CACHE_SECONDS) -- a separate, much longer-lived cache than the rest of the digest,
    because this content barely changes day to day. A failed or empty read keeps the last good list (or []) and is
    tried again after LOCAL_ACTIVITIES_RETRY_SECONDS, never held for the week. [] when nothing matching has ever
    been found, and [] without a read when config.json "local_digest_activities" names no page."""
    if not settings.LOCAL_DIGEST_ACTIVITIES_URL:
        return []
    async with _activities_lock:
        cache = _activities_cache
        if cache["data"] is not None and time.time() - cache["t"] < cache["ttl"]:
            return cache["data"]
        try:
            data = await asyncio.wait_for(_read_activities(), settings.CARTAGENA_ACTIVITIES_TIMEOUT_SECONDS)
        except asyncio.TimeoutError as e:
            warn_once(log, "Cartagena activities read (timed out)", e)
            data = None
        if data:
            cache.update(t=time.time(), data=data, ttl=settings.LOCAL_ACTIVITIES_CACHE_SECONDS)
        else:
            cache.update(t=time.time(), data=cache["data"] or [], ttl=settings.LOCAL_ACTIVITIES_RETRY_SECONDS)
        return cache["data"]
