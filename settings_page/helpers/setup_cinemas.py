"""Cinemas: the checks, OpenStreetMap's free place search and the typed cinema questions."""

import json
import re
import urllib.parse

import setup_web
from setup_basics import (
    BadAnswer,
    check_number,
    finite_number,
    get_dotted,
    no_hidden,
    web_address,
)

CINEMAS_MAX = 5  # R-VLC-09: "every cinema in my city" saves five cinemas at most
CINEMAS_LISTED = 30  # cinemas shown to pick from
# OpenStreetMap's free place search (no account or key). Its rules ask for a User-Agent naming
# the program (USER_AGENT above names no person) and for one request at a time, as here.
NOMINATIM_URL = "https://nominatim.openstreetmap.org/search?"
# The credit OpenStreetMap asks for wherever its data is shown, with its copyright page
OSM_CREDIT = "\u00a9 OpenStreetMap contributors (https://www.openstreetmap.org/copyright)"
CINEMA_RADIUS_DEGREES = 0.15  # the box searched around the city's position (about 10 miles)


def check_cinemas(raw):
    """Cinemas as [{"name", "url"}], five at most (an answers file gives this list)."""
    if not isinstance(raw, list):
        raise BadAnswer("Cinemas must be a list of name and web address blocks.")
    if len(raw) > CINEMAS_MAX:
        raise BadAnswer(f"Please name {CINEMAS_MAX} cinemas at most.")
    out = []
    for entry in raw:
        if not isinstance(entry, dict):
            raise BadAnswer("Each cinema must be a block of name and web address.")
        name = " ".join(no_hidden(str(entry.get("name") or "")).split())[:60]
        if not name:
            raise BadAnswer("Each cinema needs a name.")
        out.append({"name": name, "url": web_address(entry.get("url") or "")})
    return out


CINEMA_KEYS = ("mode", "theater_name", "theater_url", "theaters", "city", "coming_soon_url")


def cinema_named(block):
    """Return the saved cinema in words: its name, or every listed cinema of the city."""
    if block.get("mode") == "city":
        return f"every listed cinema in {block.get('city') or 'your city'}"
    return str(block.get("theater_name") or block.get("theater_url") or "your cinema")


def _ask_address(prompt, input_fn, print_fn, keep=""):
    """Ask for a web address until one fits; Enter keeps `keep`; skip gives ""."""
    while True:
        raw = input_fn(prompt).strip()
        if raw == "" and keep:
            return keep
        if raw.lower() in ("", "skip"):
            return ""
        try:
            return web_address(raw)
        except BadAnswer as problem:
            print_fn(str(problem))


def _ask_missing_address(name, input_fn, print_fn):
    """Ask a listed cinema's showtimes web address; Enter asks again, only skip gives ""."""
    while True:
        raw = input_fn("The cinema's showtimes web address (or skip): ").strip()
        if raw.lower() == "skip":
            return ""
        if not raw:
            print_fn(f"The In Theaters card needs {name}'s showtimes web address. Search for "
                     "the cinema's name in your web browser, open the page of its website that "
                     "lists the showtimes, and copy the address from the address bar. Or type "
                     "skip to leave the cinema out.")
            continue
        try:
            return web_address(raw)
        except BadAnswer as problem:
            print_fn(str(problem))


def _ask_own_cinema(input_fn, print_fn):
    """Ask for the person's own cinema: its name and showtimes web address (None: skipped)."""
    while True:
        name = " ".join(input_fn("The cinema's name (or skip): ").split())[:60]
        if name.lower() == "skip":
            return None
        if name:
            break
        print_fn("The cinema needs a name.")
    url = _ask_address("The cinema's showtimes web address (or skip): ", input_fn, print_fn)
    if not url:
        print_fn("Without its web address the In Theaters card cannot read it.")
        return None
    return {"mode": "single_theater", "theater_name": name, "theater_url": url}


CINEMA_KEY_NOTE = ("Most cinema sites need an Anthropic key to read their times; with no key "
                   "the card will say so. (A key saved at an earlier setup is used.)")
CINEMA_KEY_USED = ("The Anthropic key you gave will be used to read the cinema's times when "
                   "its site does not list them in a form the assistant can read by itself.")


def listed_cinemas(cfg, cinemas_fn, print_fn, has_key=False):
    """List the cinemas near the saved position; [] (and say why) when there are none.

    With the list goes a plain note on the Anthropic key: few cinema sites give their times
    in a form read without one, and no web address tells which, so no cinema is marked.
    """
    loc = cfg.get("location") if isinstance(cfg.get("location"), dict) else {}
    lat, lon = finite_number(loc.get("latitude")), finite_number(loc.get("longitude"))
    if lat is None or lon is None:
        print_fn("\nYour city's position is not saved, so the cinemas near it cannot be "
                 "listed. Type 'own' to give your cinema's name and web address.")
        return []
    try:
        listed = cinemas_fn(lat, lon)
    except Exception:  # boundary: no internet or a bad answer must not stop the setup
        print_fn("\nCould not get the list of cinemas just now, so the list is blank. Type "
                 "'own' to give your cinema's name and web address.")
        return []
    listed = [c for c in listed or [] if isinstance(c, dict) and c.get("name")][:CINEMAS_LISTED]
    if not listed:
        print_fn("\nNo cinemas were found near your city in the free map data. Type 'own' to "
                 "give your cinema's name and web address.")
        return []
    print_fn("\nCinemas near your city (from OpenStreetMap):")
    print_fn(f"  Map data {OSM_CREDIT}.")
    for num, cinema in enumerate(listed, 1):
        where = cinema.get("url") or "no web address listed"
        print_fn(f"  {num}. {cinema['name']} ({where})")
    print_fn(CINEMA_KEY_USED if has_key else CINEMA_KEY_NOTE)
    return listed


def _pick_cinema(q, listed, input_fn, print_fn):
    """Return the new cinema block the person picks from the list, or None when skipped."""
    if listed:
        hint = ("(a number from the list, 'all' for every listed cinema in your city, 'own' to "
                "type its name and web address; or skip)")
    else:
        hint = "(type 'own' to give its name and web address, or skip)"
    while True:
        raw = input_fn(f"{q['prompt']} {hint}: ").strip().lower()
        if raw in ("", "skip"):
            return None
        if raw == "own":
            return _ask_own_cinema(input_fn, print_fn)
        if raw == "all" and listed:
            with_site = [{"name": c["name"], "url": c["url"]} for c in listed if c.get("url")]
            if with_site:
                return {"mode": "city", "theaters": with_site[:CINEMAS_MAX]}
            print_fn("None of the listed cinemas gives a web address: pick one by number and "
                     "type its address, or type 'own'.")
            continue
        try:
            number = check_number(raw, 1, max(len(listed), 1), whole=True) if listed else None
        except BadAnswer as problem:
            print_fn(str(problem))
            continue
        if number is None:
            print_fn("Please type own, or skip.")
            continue
        cinema = listed[number - 1]
        if cinema.get("url"):
            url = _ask_address(f"Its showtimes web address [{cinema['url']}] (Enter keeps it, "
                               "or type the page that lists its showtimes): ",
                               input_fn, print_fn, keep=cinema["url"])
        else:
            url = _ask_missing_address(cinema["name"], input_fn, print_fn)
        if not url:
            print_fn("Without its web address the In Theaters card cannot read it.")
            return None
        return {"mode": "single_theater", "theater_name": cinema["name"], "theater_url": url}


def ask_cinema(q, old, cfg, cinemas_fn, input_fn, print_fn, has_key=False):
    """Ask which cinema the cards read. Returns (block, is_new): (None, False) when skipped.

    `has_key`: an Anthropic key was given at this setup (the list's note then says it is used).
    """
    print_fn(f"\n{q['why']}")
    if isinstance(old, dict) and old.get("mode"):
        while True:
            raw = input_fn(f"{q['prompt']} [keep the cinema set before: {cinema_named(old)}] "
                           "(Enter keeps it, 'new' picks again, or skip): ").strip().lower()
            if raw == "":
                return old, False
            if raw == "skip":
                return None, False
            if raw == "new":
                break
            print_fn("Please press Enter, or type new or skip.")
    listed = listed_cinemas(cfg, cinemas_fn, print_fn, has_key)
    chosen = _pick_cinema(q, listed, input_fn, print_fn)
    return chosen, chosen is not None


def save_cinema(cfg, block):
    """Write a newly picked cinema, dropping the old cinema's addresses (they would be wrong)."""
    cinema = cfg.get("cinema") if isinstance(cfg.get("cinema"), dict) else {}
    for key in CINEMA_KEYS:
        cinema.pop(key, None)
    cinema.update(block)
    city = get_dotted(cfg, "location.city")
    if isinstance(city, str) and city.strip():
        cinema["city"] = city.strip()
    cfg["cinema"] = cinema


def lookup_cinemas(lat, lon):
    """Return the cinemas near a position from OpenStreetMap's free place search.

    Each is {"name", "url"}: its web address from the map data ("" when it lists none or the
    address is not an http(s) one), each name once (names that differ only in spacing or
    letter case are one cinema, with any address one of them gives), in the search's own order.
    Names and addresses are map data typed by anyone, so they are cut short and checked.
    Raises OSError or ValueError when the list cannot be read.
    """
    d = CINEMA_RADIUS_DEGREES
    query = urllib.parse.urlencode({
        "amenity": "cinema", "format": "jsonv2", "extratags": 1, "limit": 40, "bounded": 1,
        "viewbox": f"{lon - d:.5f},{lat + d:.5f},{lon + d:.5f},{lat - d:.5f}"})
    data = json.loads(setup_web.fetch(NOMINATIM_URL + query).decode("utf-8"))
    if not isinstance(data, list):
        raise ValueError("the place search did not answer with a list")
    cinemas, seen = [], {}  # name with no spaces, any letters -> its entry
    for item in data:
        if not isinstance(item, dict):
            continue
        name = " ".join(no_hidden(str(item.get("name") or "")).split())[:60]
        if not name:
            continue
        same = "".join(name.split()).casefold()  # "Star Lantern" and "STARLANTERN" are one
        tags = item.get("extratags") if isinstance(item.get("extratags"), dict) else {}
        url = ""
        for key in ("website", "contact:website", "url"):
            raw = str(tags.get(key) or "").strip()
            if not raw:
                continue
            if not re.match(r"^[a-z][a-z0-9+.-]*:", raw, re.I):
                raw = "https://" + raw  # map data often leaves the https:// off
            try:
                url = web_address(raw) if len(raw) <= 300 else ""
            except BadAnswer:
                url = ""
            break
        if same in seen:  # listed once; it keeps a web address any of its entries gives
            if url and not seen[same]["url"]:
                seen[same]["url"] = url
            continue
        seen[same] = {"name": name, "url": url}
        cinemas.append(seen[same])
    return cinemas[:CINEMAS_LISTED]


NO_CITY_CINEMA_NOTE = (
    "No city was given, so the cinema cards are switched off: In Theaters and Coming Soon sit in "
    "your city's section of the page, which needs a city. Run setup again and type your city to "
    "switch them on.")


def finish_cinema(cfg, answers):
    """Give a cinema named in an answers file its city, and one cinema its mode."""
    cinema = cfg.get("cinema")
    if answers.get("cinema_wanted") is not True or not isinstance(cinema, dict):
        return
    city = get_dotted(cfg, "location.city")
    if not cinema.get("city") and isinstance(city, str) and city.strip():
        cinema["city"] = city.strip()
    if cinema.get("theater_url") and not cinema.get("mode"):
        cinema["mode"] = "single_theater"
