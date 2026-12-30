"""The city pick list: places that match what the person types, from first_run's lookup.

The page never calls the map service itself: the server asks first_run.GEOCODE_URL (free, no
account or key) and sends the page plain places. Looked-up names are data typed by anyone, so
hidden characters are dropped and every text is cut short.
"""

import json
import urllib.parse

import first_run
import setup_web

import setup_page  # noqa: F401  (puts first_run's folder on the import path)

PLACES_MAX = 10  # places asked for and shown
TYPED_MIN = 2  # letters typed before anything is looked up
TYPED_MAX = 100  # letters of the typed text sent
TEXT_MAX = 80  # letters kept of one looked-up name

NOT_FOUND = "No place by that name was found. Type the city, state or region and country."
NO_LOOKUP = ("The place list could not be reached. Type the city, state or region and "
             "country, and the rest can be filled in by hand.")


def _text(value):
    """One looked-up name: no hidden characters, single spaces, cut short."""
    return " ".join(first_run.no_hidden(str(value or "")).split())[:TEXT_MAX]


def _place(item):
    """One place from the lookup's answer, or None when it has no name or no position."""
    if not isinstance(item, dict):
        return None
    lat = first_run.finite_number(item.get("latitude"))
    lon = first_run.finite_number(item.get("longitude"))
    name = _text(item.get("name"))
    if not name or lat is None or lon is None or abs(lat) > 90 or abs(lon) > 180:
        return None
    return {"name": name, "region": _text(item.get("admin1")),
            "county": _text(item.get("admin2")), "country": _text(item.get("country")),
            "country_code": _text(item.get("country_code")).upper()[:2],
            "latitude": float(lat), "longitude": float(lon),
            "timezone": _text(item.get("timezone"))}


def _label(place, with_county=False):
    parts = [place["name"]]
    if with_county:
        parts.append(place["county"])
    parts += [place["region"], place["country"]]
    return ", ".join(p for p in parts if p)


def find_places(text, fetch=None):
    """Return {"places": [...], "problem": str} for the typed text; never raises.

    Each place has name, region, county, country, country_code, latitude, longitude, timezone
    and label. Two places with the same label get their county in it. `fetch(url, timeout)`
    reads the address (default: setup_web.fetch, looked up when called).
    """
    typed = " ".join(first_run.no_hidden(str(text or "")).split())[:TYPED_MAX]
    if len(typed) < TYPED_MIN:
        return {"places": [], "problem": ""}
    fetch = fetch or setup_web.fetch
    query = urllib.parse.urlencode({"name": typed, "count": PLACES_MAX, "language": "en",
                                    "format": "json"})
    try:
        data = json.loads(fetch(first_run.GEOCODE_URL + query,
                                timeout=first_run.FETCH_TIMEOUT).decode("utf-8"))
    except Exception:  # boundary: no internet, a slow or odd answer: the person types it
        return {"places": [], "problem": NO_LOOKUP}
    results = data.get("results") if isinstance(data, dict) else None
    places = [p for p in map(_place, results if isinstance(results, list) else []) if p]
    places = places[:PLACES_MAX]
    plain = [_label(p) for p in places]
    for place, label in zip(places, plain):
        place["label"] = _label(place, with_county=plain.count(label) > 1)
    return {"places": places, "problem": "" if places else NOT_FOUND}
