"""The local news card's page-read parts: newspapers without a feed, and an activities page.

The installer package's plain copy. Both come only from config.json (the setup writes them;
features.local_extras_config() cleans them):

- "local_sources": a newspaper with no feed of its own, read like a page a visitor sees, in the
  shared hidden Chrome. Its article links are found by their own address shape (the entry's
  "href_regex"), never by the page's CSS, so a redesign gives fewer links, never wrong ones.
- "activities_source": one listings page read about once a week; only the lines holding one of
  the person's own words are kept, so a redesign gives an empty list, never a made-up activity.

A page that cannot be read gives that one source an empty list (marked "ok": False) and keeps
its last good list, a newspaper's for two hours at most (R-CTG-14); it never holds up or blanks
the others (R-VLC-06). Page text is untrusted data: it is listed, translated only when a key is
saved, and never obeyed.
"""

import asyncio
import contextlib
import logging
import re
import time
import urllib.parse

from playwright import async_api
from services.city_digest import (
    PAPER_LIMIT,
    PAPERS_MAX,
    STALE_MAX_SECONDS,
    cut_at_word,
    plain_text,
    safe_link,
    translate_titles,
)

import features
import settings
from services import chrome_debug
from util.logutil import warn_once

log = logging.getLogger("assistant.city_extras")
PAGE_SETTLE_MS = 2000  # a short wait after a page loads, before it is read
PAGE_TIMEOUT_MS = 30000

# Runs in the page: every distinct link whose address matches the newspaper's article shape,
# with its visible text as the headline (six words or more: a headline, not a menu or tag link).
LINK_EXTRACT_JS = r"""
(hrefPattern) => {
    const re = new RegExp(hrefPattern);
    const seen = new Set();
    const out = [];
    for (const a of document.querySelectorAll('a[href]')) {
        const href = a.href;
        if (!re.test(href) || seen.has(href)) continue;
        const text = (a.textContent || '').replace(/\s+/g, ' ').trim();
        if (text.length < 12 || text.split(' ').length < 6) continue;
        seen.add(href);
        out.push({ text, href });
    }
    return out;
}
"""

# Runs in the activities page: every heading, link or short block of a plausible length, by its
# text, with the link it sits in when there is one.
ACTIVITIES_EXTRACT_JS = r"""
() => {
    const byText = new Map();
    for (const e of document.querySelectorAll('h1,h2,h3,h4,a,span,div,li')) {
        const text = (e.textContent || '').replace(/\s+/g, ' ').trim();
        if (text.length <= 8 || text.length >= 120) continue;
        const link = e.tagName === 'A' ? e : e.closest('a');
        const href = link ? link.href : '';
        const known = byText.get(text);
        if (known === undefined || (href && !known)) byText.set(text, href);
    }
    return Array.from(byText, ([text, href]) => ({ text, href }));
}
"""

_page_cache = {}  # url -> {"t": time, "items": [...]}, the last good read of each page
_activities_cache = {"t": 0.0, "data": None, "ttl": 0.0, "key": None}
_activities_lock = asyncio.Lock()


@contextlib.asynccontextmanager
async def _debug_tab():
    """Open a new tab in the shared hidden Chrome, closed again on the way out."""
    async with async_api.async_playwright() as pw:
        browser = await chrome_debug.connect(pw)
        context = browser.contexts[0] if browser.contexts else await browser.new_context()
        page = await context.new_page()
        try:
            yield page
        finally:
            with contextlib.suppress(async_api.Error):
                await page.close()


async def _evaluate(url, script, *args):
    """Open one page in the hidden Chrome and run one read script in it."""
    with chrome_debug.in_use():
        status = await asyncio.to_thread(chrome_debug.ensure_running)
        if status not in ("running", "started"):
            raise OSError("the hidden browser is not running")
        async with _debug_tab() as page:
            await page.goto(url, wait_until="domcontentloaded", timeout=PAGE_TIMEOUT_MS)
            await page.wait_for_timeout(PAGE_SETTLE_MS)
            return await page.evaluate(script, *args)


async def _read_links(url, href_pattern, limit):
    """[{"title", "url"}] of one newspaper page's own article links; raises on a failed read.

    Only http(s) links are kept (safe_link); a headline with any other link shows unlinked.
    """
    items = await _evaluate(url, LINK_EXTRACT_JS, href_pattern)
    picked = [(cut_at_word(plain_text(it["text"]), 200), safe_link(it.get("href")))
              for it in items or [] if plain_text(it.get("text"))][:limit]
    pairs = await asyncio.to_thread(translate_titles, picked)
    return [{"title": t, "url": u} for t, u in pairs]


async def _read_one_page(entry):
    """One links-page newspaper as a card section; a failure keeps its last list two hours."""
    url = entry["url"]
    cached = _page_cache.get(url)
    if cached and time.time() - cached["t"] < settings.LOCAL_EXTRAS_CACHE_SECONDS:
        return {"name": entry["name"], "url": url, "ok": True, "items": cached["items"]}
    try:
        items = await asyncio.wait_for(
            _read_links(url, entry["href_regex"], min(entry["limit"], PAPER_LIMIT)),
            settings.LOCAL_EXTRAS_TIMEOUT_SECONDS)
    except (async_api.Error, OSError, asyncio.TimeoutError, ValueError, KeyError) as e:
        warn_once(log, f"newspaper page {entry['name']}", e)
        kept = cached and time.time() - cached["t"] <= STALE_MAX_SECONDS
        old = cached["items"] if kept else []
        return {"name": entry["name"], "url": url, "ok": bool(old), "items": old}
    if items:
        _page_cache[url] = {"t": time.time(), "items": items}
    else:  # a good read with nothing in it: the old list is over
        _page_cache.pop(url, None)
    return {"name": entry["name"], "url": url, "ok": True, "items": items}


async def get_page_papers(cfg=None):
    """Read the newspapers that are pages ("local_sources"), within three newspapers in all.

    Returns [{"name", "url", "ok", "items"}]. Never raises.
    """
    extras = features.local_extras_config(cfg)
    room = max(0, PAPERS_MAX - len(extras["rss"][:PAPERS_MAX]))
    entries = extras["sources"][:room]
    if not entries:
        return []
    found = await asyncio.gather(*(_read_one_page(e) for e in entries), return_exceptions=True)
    out = []
    for entry, got in zip(entries, found):
        if isinstance(got, BaseException):
            warn_once(log, f"newspaper page {entry['name']}", got)
            got = {"name": entry["name"], "url": entry["url"], "ok": False, "items": []}
        out.append(got)
    return out


async def _read_activity_texts(url):
    """Return the listings page's texts with their links; raises on a failed read."""
    return await _evaluate(url, ACTIVITIES_EXTRACT_JS)


# Page furniture, never an activity: a contents number ("2.3 By boat"), an edit link, a toggle.
NAV_TEXT = re.compile(r"^\d+\.\d+\s|\[edit\]|toggle|subsection", re.I)


def _pick_activities(items, keywords, limit):
    """Keep the texts holding one of the person's words, one per activity.

    A text that only adds words to one already picked is the same activity; the shorter text
    and any link win. Only http(s) links are kept (safe_link), so a bad link never wins.
    """
    picked = []
    for it in items or []:
        text, href = plain_text(it.get("text")), safe_link(it.get("href"))
        low = text.lower()
        if NAV_TEXT.search(text) or not any(k in low for k in keywords):
            continue
        same = next((i for i, (p, _) in enumerate(picked)
                     if low.startswith(p.lower()) or p.lower().startswith(low)), None)
        if same is not None:
            old_text, old_href = picked[same]
            picked[same] = (text[:160] if len(text) < len(old_text) else old_text,
                            old_href or href)
            continue
        picked.append((text[:160], href))
        if len(picked) >= limit:
            break
    return picked


WIKIVOYAGE_HOST = "wikivoyage.org"
WIKIVOYAGE_LICENSE = "CC BY-SA 4.0"
WIKIVOYAGE_LICENSE_URL = "https://creativecommons.org/licenses/by-sa/4.0/"


def _credit(url, items):
    """Return the Wikivoyage credit for a list read from a wikivoyage.org page, else None.

    Only wikivoyage.org and its subdomains are credited (by the address's own host, never a
    word elsewhere in it), and only when the list holds at least one line (R-INS-26).
    """
    try:
        host = (urllib.parse.urlsplit(str(url)).hostname or "").lower().rstrip(".")
    except ValueError:
        return None
    if not items or not (host == WIKIVOYAGE_HOST or host.endswith("." + WIKIVOYAGE_HOST)):
        return None
    if str(url).lower().startswith("http://"):  # the card links https pages only
        url = "https://" + str(url)[len("http://"):]
    return {"page_url": url, "license": WIKIVOYAGE_LICENSE,
            "license_url": WIKIVOYAGE_LICENSE_URL}


def _with_credit(answer, url):
    """Add the Wikivoyage credit to the card's activities answer when it is owed."""
    credit = _credit(url, answer["items"])
    if credit:
        answer["credit"] = credit
    return answer


async def get_activities(cfg=None):
    """Return {"title", "items": [{"title", "url"}]} from the person's activities page.

    Read about once a week; None when no page is set. A failed read keeps the last good list
    and is tried again after LOCAL_ACTIVITIES_RETRY_SECONDS. A list read from a Wikivoyage
    page also carries "credit": {"page_url", "license", "license_url"} (R-INS-26).
    """
    spec = features.local_extras_config(cfg)["activities"]
    if not spec:
        return None
    key = (spec["url"], tuple(spec["keywords"]))
    async with _activities_lock:
        cache = _activities_cache
        if (cache["key"] == key and cache["data"] is not None
                and time.time() - cache["t"] < cache["ttl"]):
            return _with_credit({"title": spec["title"], "items": cache["data"]}, spec["url"])
        old = cache["data"] if cache["key"] == key else None
        try:
            items = await asyncio.wait_for(_read_activity_texts(spec["url"]),
                                           settings.LOCAL_EXTRAS_TIMEOUT_SECONDS)
            picked = _pick_activities(items, spec["keywords"], min(spec["limit"], PAPER_LIMIT))
            pairs = await asyncio.to_thread(translate_titles, picked) if picked else []
            data = [{"title": t, "url": u} for t, u in pairs]
        except (async_api.Error, OSError, asyncio.TimeoutError, ValueError, KeyError) as e:
            warn_once(log, "activities page", e)
            data = None
        if data:
            cache.update(t=time.time(), data=data, key=key,
                         ttl=settings.LOCAL_ACTIVITIES_CACHE_SECONDS)
        else:
            cache.update(t=time.time(), data=old or [], key=key,
                         ttl=settings.LOCAL_ACTIVITIES_RETRY_SECONDS)
        return _with_credit({"title": spec["title"], "items": cache["data"]}, spec["url"])
