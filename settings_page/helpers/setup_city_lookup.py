"""A typed city's position (Open-Meteo's free geocoding) and a newspaper's own feed."""

import json
import re
import urllib.parse

import setup_web
from setup_basics import finite_number, no_hidden

NEWSPAPERS_MAX = 3  # R-VLC-06: up to three local newspapers
NEWSPAPER_LIMIT = 5  # headlines kept per newspaper on the card
GEOCODE_URL = "https://geocoding-api.open-meteo.com/v1/search?"  # free, no account or key


def lookup_city(name):
    """Look the typed city up in Open-Meteo's free geocoding (None when it is not found).

    Returns {"name", "region", "country", "country_code", "latitude", "longitude",
    "timezone"}. Raises OSError or ValueError when the lookup cannot be made.
    """
    query = urllib.parse.urlencode({"name": name, "count": 1, "language": "en",
                                    "format": "json"})
    data = json.loads(setup_web.fetch(GEOCODE_URL + query).decode("utf-8"))
    results = data.get("results") if isinstance(data, dict) else None
    first = results[0] if isinstance(results, list) and results else None
    if not isinstance(first, dict):
        return None
    lat, lon = finite_number(first.get("latitude")), finite_number(first.get("longitude"))
    if lat is None or lon is None:
        return None
    def text(key, default=""):
        return no_hidden(str(first.get(key) or default)).strip()

    return {"name": text("name", name), "region": text("admin1"), "country": text("country"),
            "country_code": text("country_code").upper(),
            "latitude": float(lat), "longitude": float(lon), "timezone": text("timezone")}


_LINK_TAG = re.compile(r"<link\b[^>]*>", re.I)
_ATTR = re.compile(r"""([a-z-]+)\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+))""", re.I)
_FEED_TYPES = ("application/rss+xml", "application/atom+xml")


def find_feed(url):
    """Find a newspaper's own feed: the page itself, or a feed link in its head.

    Returns {"kind": "rss", "url": feed} when one is found, else {"kind": "page", "url": url}.
    Raises OSError or ValueError when the page cannot be read.
    """
    text = setup_web.fetch(url).decode("utf-8", "replace")
    head = text.lstrip()[:2000].lower()
    if head.startswith("<rss") or (head.startswith("<?xml") and ("<rss" in head
                                                                 or "<feed" in head)):
        return {"kind": "rss", "url": url}
    for tag in _LINK_TAG.findall(text[:300000]):
        attrs = {m.group(1).lower(): next(g for g in m.groups()[1:] if g is not None)
                 for m in _ATTR.finditer(tag)}
        if ("alternate" in attrs.get("rel", "").lower().split()
                and attrs.get("type", "").lower() in _FEED_TYPES and attrs.get("href")):
            feed = urllib.parse.urljoin(url, attrs["href"].strip())
            if re.match(r"^https?://", feed):
                return {"kind": "rss", "url": feed}
    return {"kind": "page", "url": url}


def links_pattern(url):
    """Return a regular expression for a newspaper page's own article links.

    The same site, and a last path part with at least two hyphens (an article's words); never a
    menu link like /about.
    """
    host = (urllib.parse.urlsplit(url).hostname or "").lower()
    if host.startswith("www."):
        host = host[4:]
    word = "[A-Za-z0-9]+"
    return (rf"^https?://(?:www\.)?{re.escape(host)}/(?:[^/?#]+/)*"
            rf"[^/?#]*{word}-{word}-{word}[^/?#]*/?(?:[?#].*)?$")


def paper_entries(papers, feed_fn, print_fn):
    """Each newspaper as a feed entry when it has its own feed, else as a page of links."""
    rss, pages = [], []
    for paper in papers[:NEWSPAPERS_MAX]:
        name, url = paper["name"], paper["url"]
        try:
            found = feed_fn(url)
        except Exception:  # boundary: a page that cannot be read must not stop the setup
            found = None
            print_fn(f"{name}: its page could not be read just now, so it will be read as a "
                     "page of headline links.")
        if found and found.get("kind") == "rss" and found.get("url"):
            rss.append({"name": name, "url": found["url"], "limit": NEWSPAPER_LIMIT,
                        "on_card": True})
            print_fn(f"{name}: found its own feed.")
            continue
        if found is not None:
            print_fn(f"{name}: no feed found, so its page will be read for headline links.")
        pages.append({"name": name, "url": url, "href_regex": links_pattern(url),
                      "limit": NEWSPAPER_LIMIT})
    return rss, pages


def papers_now(cfg):
    """Return the newspapers already saved, as [{"name", "url"}] (Enter keeps them)."""
    out = []
    for key in ("local_rss", "local_sources"):
        for entry in cfg.get(key) or []:
            if isinstance(entry, dict) and entry.get("name") and entry.get("url"):
                out.append({"name": entry["name"], "url": entry["url"]})
    return out
