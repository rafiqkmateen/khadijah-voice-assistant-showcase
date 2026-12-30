"""Which city is meant: asking the person to confirm it, and telling whether it changed.

A city typed in a run is looked up, confirmed ('Is that your city?') and kept or replaced;
the place values and the newspapers of a city that was replaced are dropped (R-INS-25).
"""

import unicodedata

import personal_path  # the program folder, where util\geo.py is
from setup_answers import ask_one
from setup_basics import YES, drop_dotted, finite_number, get_dotted, put_dotted
from setup_cinemas import NO_CITY_CINEMA_NOTE
from setup_questions import QUESTIONS

km_apart = personal_path.load_util("assistant_geo", "geo.py").km_apart

CITY_YES = YES | {"", "yeah", "yep", "ok", "sure"}  # "Is that your city?": Enter means yes


def _say_found(found, print_fn):
    """Tell the person what the city lookup found, to keep or correct."""
    where = _where(found)
    print_fn(f"\nFound {where}.")


def position_saved(cfg):
    """Return True when the saved city already has a real latitude and longitude."""
    return position_now(cfg, ()) is not None


def _where(found):
    """Return the found city in words: name, region and country."""
    return ", ".join(p for p in (found.get("name"), found.get("region"),
                                 found.get("country")) if p)


def agree_city(q, value, found, lookup_fn, input_fn, print_fn):
    """Ask whether the found city is the right one; return (value, found, agreed).

    Yes (or Enter, or a word in CITY_YES) keeps it: its position, time zone and country are
    saved without more questions, and the city is saved by its own name, the text before the
    first comma ("London, United Kingdom" gives London). No asks for the city again, with its
    country, up to three times; after that the position questions are asked as before (agreed
    False) and the text typed is kept whole.
    """
    for _ in range(3):
        reply = input_fn("Is that your city? (yes or no, Enter means yes): ").strip().lower()
        if reply in CITY_YES:
            return value.split(",")[0].strip() or value, found, True
        print_fn("Type your city again with its country, for example London, United Kingdom.")
        again = ask_one(q, None, input_fn, print_fn)
        if again is None:
            return None, {}, False
        value = again
        found = look_up_city(lookup_fn, value, print_fn)
        if not found:
            return value, found, False
    return value, found, False


def look_up_city(lookup_fn, city, print_fn):
    """Look the typed city up; return what was found, or {} (the answers stay blank)."""
    try:
        found = lookup_fn(city)
    except Exception:  # boundary: no internet or a bad answer must not stop the setup
        found = None
    if found:
        _say_found(found, print_fn)
        return found
    print_fn("\nCould not find that city's position just now. Type it below if you know it, "
             "or skip it (the weather line needs it).")
    return {}


def saved_city(cfg):
    """Return the city saved in the settings, or an empty text."""
    city = get_dotted(cfg, "location.city")
    return city.strip() if isinstance(city, str) and city.strip() else ""


def city_for_cinema(cfg, answers, typed, lookup_fn, input_fn, print_fn):
    """Make sure cinema has a city: ask it now when none is saved (typed only).

    Returns (has_city, found, agreed). The cinema cards sit in the city's section, so cinema
    with no city would never show. A city typed here is looked up and confirmed like the city
    question ("Is that your city?"): a yes saves its position, time zone and country (agreed,
    so the caller finds its newspapers and activities page); three noes ask the place
    questions instead, so nothing unconfirmed is saved silently. It switches the local news
    card on too. A skip, a no with nothing typed after it, or an answers file with no city
    gives has_city False: the caller switches cinema off, and the person is told why.
    """
    if saved_city(cfg):
        return True, None, False
    if typed:
        print_fn("\nThe cinema cards sit in your city's section of the page, so they need your "
                 "city, and none is saved yet.")
        city = " ".join(input_fn("The city for the cinema cards (or skip): ").split())[:80]
        if city and city.lower() != "skip":
            city_q = next(q for q in QUESTIONS if q["id"] == "city")
            try:
                found = lookup_fn(city) or {}
            except Exception:  # boundary: no internet or a bad answer must not stop the setup
                found = {}
            agreed, confirmed = False, bool(found)  # confirmed: "Is that your city?" was asked
            if found:
                _say_found(found, print_fn)
                city, found, agreed = agree_city(city_q, city, found, lookup_fn, input_fn,
                                                  print_fn)
            else:
                print_fn("Could not find that city's position just now, so the cinemas near "
                         "it cannot be listed; type 'own' below to give your cinema.")
            if city is not None:
                put_dotted(cfg, "location.city", city)
                answers["city"] = city
                # No city was saved before, so nothing here removes a saved place value: a
                # field the lookup lacks, a failed lookup or a skipped question keeps it.
                for q in QUESTIONS:
                    if not q.get("found"):
                        continue
                    saved = get_dotted(cfg, q["target"])
                    if agreed:
                        value = found.get(q["found"])
                    elif confirmed:  # three noes: the place is typed, as at the city question
                        keep = saved if saved not in (None, "") else found.get(q["found"])
                        value = ask_one(q, None if keep in (None, "") else keep, input_fn,
                                    print_fn)
                    else:
                        value = None
                    if value not in (None, ""):
                        put_dotted(cfg, q["target"], value)
                return True, found, agreed
    print_fn("\n" + NO_CITY_CINEMA_NOTE)
    return False, None, False


def saved_place(cfg, lookup_fn=None):
    """Return the saved city and place in the shape of a city lookup, for the finders.

    The saved text may hold the region or country too ("Paris, France"), so the city is looked
    up again for its own name and region; the region is taken only when the place found lies
    within SAME_CITY_KM of the saved position (never a namesake's). Offline, or for a namesake,
    the name is the saved text before its first comma. The saved position is always kept.
    """
    loc = cfg.get("location") if isinstance(cfg.get("location"), dict) else {}
    text = saved_city(cfg)
    place = {"name": text.split(",")[0].strip() or text, "region": "",
             "latitude": loc.get("latitude"), "longitude": loc.get("longitude"),
             "country": loc.get("country") or "", "country_code": loc.get("country_code") or "",
             "timezone": cfg.get("timezone")}
    try:
        found = lookup_fn(text) if lookup_fn and text else None
        near = km_apart((found["latitude"], found["longitude"]),
                         (place["latitude"], place["longitude"])) <= SAME_CITY_KM
    except Exception:  # boundary: no internet or a bad answer keeps the saved text's name
        found, near = None, False
    if found and near and str(found.get("name") or "").strip():
        place["name"] = str(found["name"]).strip()
        place["region"] = str(found.get("region") or "").strip()
    return place


SAME_CITY_KM = 5  # R-INS-25: two positions this close are one city, whatever its name


def _name_part(city):
    """Return a city name for comparing: the part before the first comma (R-INS-25)."""
    return city_key(str(city or "").split(",")[0])


def city_changed(old_city, old_pos, new_city, new_pos, agreed=False, from_file=False):
    """Tell whether there is proof that the city changed from the one saved (R-INS-25).

    Proof is a position this run set (a found place the person agreed to, or one typed or
    given by an answers file) more than SAME_CITY_KM from the saved one, and in an answers-file
    run that holds even when the file gives no city; or, with the old or the new position
    unknown, a city of another name that the person agreed to or that an answers file gave,
    or that comes with a position set this run while the saved position is unknown. A lookup
    that finds nothing, fails or is refused is no proof.
    """
    if not old_city:
        return False
    if from_file and old_pos and new_pos and not new_city:
        return km_apart(old_pos, new_pos) > SAME_CITY_KM  # a position alone, from the file
    if not new_city:
        return False
    if old_pos and new_pos:
        return km_apart(old_pos, new_pos) > SAME_CITY_KM
    return ((agreed or from_file or new_pos is not None)
            and _name_part(old_city) != _name_part(new_city))


def position_now(cfg, unset_place):
    """Return the (latitude, longitude) this run ends with, or None when either is unset."""
    if {"location.latitude", "location.longitude"} & set(unset_place):
        return None
    pos = (finite_number(get_dotted(cfg, "location.latitude")),
           finite_number(get_dotted(cfg, "location.longitude")))
    return None if None in pos else pos


def settle_place(cfg, answers, before, unset_place, agreed, from_file, print_fn,
                  unconfirmed=False):
    """Tell whether the city changed; act on it before any later question reads the place.

    `before` is (saved city, saved position, {target: saved value}); `unconfirmed`: a city
    typed this run was looked up and not found, failed or was refused. With proof of a change
    the place values left unset are dropped. Without it, a typed city of another name that
    was not found or not agreed gives way to the saved city and place, and Setup says so in
    one line. Run right after the place questions, so the cinema list reads the right place.
    """
    old_city, old_pos, old_place = before
    new_pos = position_now(cfg, unset_place)
    new_city = answers.get("city")
    changed = city_changed(old_city, old_pos, new_city, new_pos, agreed, from_file)
    if changed:  # the old city's place would be wrong
        for target in unset_place:
            drop_dotted(cfg, target)
    elif old_city and new_city and not agreed and not from_file and (
            unconfirmed or city_key(new_city) != city_key(old_city)):
        other = city_key(new_city) != city_key(old_city)
        put_dotted(cfg, "location.city", old_city)  # no proof: the saved city and place stay
        answers["city"] = old_city
        for target, value in old_place.items():
            if value not in (None, ""):
                put_dotted(cfg, target, value)
            elif other:  # nothing of the unconfirmed city is kept under the saved name
                drop_dotted(cfg, target)
        print_fn(f"\nKept your saved city, {old_city}, with its place, newspapers and "
                 "activities page: the city you typed was not confirmed.")
    return changed


EXTRA_KEYS = ("local_rss", "local_sources", "activities_source", "utility_alerts_url")


def forget_old_extras(cfg, answers):
    """Remove the old city's newspapers, activities and alert page, keeping what was answered."""
    given = set()
    if "newspapers" in answers:
        given.update(("local_rss", "local_sources"))
    if "activities_url" in answers:
        given.add("activities_source")
    if "utility_alerts_url" in answers:
        given.add("utility_alerts_url")
    for key in EXTRA_KEYS:
        if key not in given:
            cfg.pop(key, None)


def city_key(name):
    """Return a city name for comparing: letter case, extra spaces and accents left out."""
    text = unicodedata.normalize("NFKD", str(name or ""))
    text = "".join(c for c in text if not unicodedata.combining(c))
    return " ".join(text.casefold().split())


def is_saved_city(typed, old, cfg):
    """Tell whether the typed city is the saved one (R-INS-23); case, spaces, accents aside.

    The whole text may match, or "City, X" where City is the saved city's name and X is the
    saved country's name. Any other X (a region, another country, any code, since a country
    code can be a region's too: "Richmond, CA") is not the saved city, so a person can still
    move between towns of the same name.
    """
    if city_key(typed) == city_key(old):
        return True
    name, comma, rest = str(typed or "").partition(",")
    if not comma or not old or city_key(name) != city_key(old):
        return False
    country = city_key(get_dotted(cfg, "location.country"))
    return bool(country) and city_key(rest) == country
