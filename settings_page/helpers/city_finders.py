"""Find a city's local newspapers and an activities page for the plain installer's Setup.

Both finders use free public services (no account, no key) and never ask the person anything:

- newspapers: Wikidata's free SPARQL endpoint, the live newspapers published or based (place
  of publication, headquarters or located-in) within about 25 km of the city, most widely
  known first. Wikidata rarely records a paper's place of publication alone, so all three are
  read; checked live: a big city's main paper often has only a headquarters place. The query
  asks widely first (one paper can fill many rows) and narrowly when that fails or times out.
- activities: the city's Wikivoyage travel guide page (MediaWiki API, English edition), never
  one whose coordinates lie far from the city (a namesake elsewhere).

Every finder takes the same ``fetch(url) -> bytes`` callable as setup_web.fetch (it sends the
program's User-Agent, which Wikidata and Wikimedia ask for) and may raise. Nothing here ever
raises: a failed lookup gives [] or None, so Setup simply shows nothing found.
"""

import json
import re
import urllib.parse

import personal_path  # the program folder, where util\geo.py is

km_apart = personal_path.load_util("assistant_geo", "geo.py").km_apart

WIKIDATA_URL = "https://query.wikidata.org/sparql?"
WIKIVOYAGE_API = "https://en.wikivoyage.org/w/api.php?"
WIKIVOYAGE_PAGE = "https://en.wikivoyage.org/wiki/"
NEWSPAPER_RADIUS_KM = 25
# A travel guide page whose own coordinates lie farther than this is a namesake elsewhere.
ACTIVITIES_RADIUS_KM = 100
# Rows asked for per paper wanted: one paper can come back once per web address it lists, so
# the wide query asks enough that a big city's main paper cannot crowd out the others; when
# that query fails or times out, the narrow one is tried.
ROWS_PER_PAPER_WIDE = 40
ROWS_PER_PAPER = 4
# Plain words that mark an activity line (the vanilla reader keeps lines holding any of them).
DEFAULT_ACTIVITY_WORDS = ["tour", "hike", "beach", "museum", "kayak", "dive", "boat", "walk",
                          "market", "park", "island", "snorkel"]

_QUERY = """SELECT ?item ?itemLabel ?site ?links WHERE {{
  SERVICE wikibase:around {{
    ?place wdt:P625 ?location .
    bd:serviceParam wikibase:center "Point({lon} {lat})"^^geo:wktLiteral .
    bd:serviceParam wikibase:radius "{km}" .
  }}
  ?item wdt:P31/wdt:P279* wd:Q11032 .
  ?item wdt:P291|wdt:P159|wdt:P131 ?place .
  ?item wdt:P856 ?site .
  FILTER NOT EXISTS {{ ?item wdt:P576 ?ended }}
  ?item wikibase:sitelinks ?links .
  SERVICE wikibase:label {{ bd:serviceParam wikibase:language "en". }}
}}
ORDER BY DESC(?links)
LIMIT {rows}"""


def _web_address(value):
    """Return value when it is an http(s) address, else ""."""
    value = value.strip() if isinstance(value, str) else ""
    return value if re.match(r"^https?://[^\s/]+", value) else ""


def _prefer_https(url, fetch):
    """Return the https form of an http address when that address answers, else url as given."""
    if not url.startswith("http://"):
        return url
    secure = "https://" + url[len("http://"):]
    try:
        fetch(secure)
    except Exception:  # noqa: BLE001 - any failure just keeps the address as given
        return url
    return secure


def _newspaper_rows(found, fetch, limit, per_paper=ROWS_PER_PAPER):
    """Return the raw Wikidata result rows; raises when the lookup or its answer is bad."""
    query = _QUERY.format(lat=float(found["latitude"]), lon=float(found["longitude"]),
                          km=NEWSPAPER_RADIUS_KM, rows=max(1, limit) * per_paper)
    url = WIKIDATA_URL + urllib.parse.urlencode({"format": "json", "query": query})
    data = json.loads(fetch(url).decode("utf-8"))
    rows = data["results"]["bindings"]
    if not isinstance(rows, list):
        raise ValueError("the newspaper search did not answer with a list")
    return rows


def _newspaper_rows_wide_then_narrow(found, fetch, limit):
    """Ask widely first; when that fails or times out, ask the narrow query once."""
    try:
        return _newspaper_rows(found, fetch, limit, ROWS_PER_PAPER_WIDE)
    except Exception:  # noqa: BLE001 - a slow or broken wide answer: try the narrow one
        return _newspaper_rows(found, fetch, limit, ROWS_PER_PAPER)


def find_newspapers(found, fetch, limit=3):
    """Return up to limit live local newspapers as [{"name", "url"}], most widely known first.

    found is the city lookup's dict (its latitude and longitude are used). The name is the
    paper's English label, the url its official website (https when that address answers).
    Papers with the same name are listed once; addresses that are not http(s) are dropped.
    Returns [] when none is found or on any error.
    """
    try:
        rows = _newspaper_rows_wide_then_narrow(found, fetch, limit)
        papers = {}  # name in lower case -> {"name", "url"}, in the order first seen
        for row in rows:
            name = " ".join(str(row["itemLabel"]["value"]).split())
            url = _web_address(row["site"]["value"])
            if not name or re.fullmatch(r"Q\d+", name) or not url:
                continue
            known = papers.setdefault(name.casefold(), {"name": name, "url": url})
            if len(url.rstrip("/")) < len(known["url"].rstrip("/")):
                known["url"] = url  # the same paper's shorter address is its home page
        return [{"name": p["name"], "url": _prefer_https(p["url"], fetch)}
                for p in list(papers.values())[:max(0, limit)]]
    except Exception:  # noqa: BLE001 - a failed lookup must never stop Setup
        return []


def describe_newspapers(papers):
    """Return a plain English line about the newspapers found, for Setup to show."""
    names = [p["name"] for p in papers or []]
    if not names:
        return "No local newspapers were found."
    noun = "newspaper" if len(names) == 1 else "newspapers"
    return f"Found {len(names)} local {noun}: {', '.join(names)}"


def _too_far(page, found):
    """Tell whether the page's own coordinates lie more than ACTIVITIES_RADIUS_KM from the city.

    A page without coordinates, or a city without a position, is never too far.
    """
    spots = [c for c in page.get("coordinates") or [] if isinstance(c, dict)]
    spot = next((c for c in spots if "primary" in c), spots[0] if spots else None)
    try:
        where = [float(v) for v in (spot["lat"], spot["lon"], found["latitude"],
                                    found["longitude"])]
    except (TypeError, KeyError, ValueError):
        return False
    return km_apart(where[:2], where[2:]) > ACTIVITIES_RADIUS_KM


def _wikivoyage_page(title, fetch, found=None):
    """Return the Wikivoyage page's address for title, or None when missing, ambiguous or far."""
    query = urllib.parse.urlencode({
        "action": "query", "titles": title, "redirects": 1, "format": "json",
        "prop": "pageprops|categories|coordinates", "ppprop": "disambiguation",
        "cllimit": 50})
    data = json.loads(fetch(WIKIVOYAGE_API + query).decode("utf-8"))
    pages = data["query"]["pages"]
    for page in pages.values() if isinstance(pages, dict) else pages:
        if "missing" in page or "invalid" in page:
            return None
        if "disambiguation" in (page.get("pageprops") or {}):
            return None
        if any("disambiguation" in str(c.get("title", "")).lower()
               for c in page.get("categories") or []):
            return None
        if _too_far(page, found or {}):
            return None  # a namesake elsewhere, such as Paris, France for Paris, Texas
        name = str(page["title"]).replace(" ", "_")
        return WIKIVOYAGE_PAGE + urllib.parse.quote(name, safe="_(),")
    return None


def find_activities(found, fetch):
    """Return {"url", "keywords"} for the city's Wikivoyage travel guide, or None.

    The page tried first is the city's name, then "name, region", "name (region)" (Wikivoyage's
    own form) and "name (country)"; a missing page, a disambiguation page or a page whose
    coordinates lie more than ACTIVITIES_RADIUS_KM from the city is skipped (a page without
    coordinates is used). The keywords are DEFAULT_ACTIVITY_WORDS. Returns None when no page
    is found or on any error.
    """
    try:
        name = " ".join(str(found["name"]).split())
        titles = [name]
        region = " ".join(str(found.get("region") or "").split())
        country = " ".join(str(found.get("country") or "").split())
        if region:
            titles += [f"{name}, {region}", f"{name} ({region})"]
        if country:
            titles.append(f"{name} ({country})")
        for title in titles:
            url = _wikivoyage_page(title, fetch, found)
            if url:
                return {"url": url, "keywords": list(DEFAULT_ACTIVITY_WORDS)}
    except Exception:  # noqa: BLE001 - a failed lookup must never stop Setup
        return None
    return None
