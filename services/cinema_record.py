"""Read a city record: plain `name = value` lines, values only.

A record never holds script, a pattern or a page selector: only words, names of a page's own
parts, a time zone and a few web addresses. Only the names in SINGLE, PAIRS and WORDS are taken;
any other name, a line that is not `name = value`, a value that looks like script, or an address
that is not an ordinary https address on the saved site is refused with a RecordError that says
which line, never what the line holds. The one address allowed off the saved site is the picture
address (`poster_url`): the pictures are held elsewhere, so the record names that address whole,
https only, no login, no number-only host.

A person's own record may name the shipped one it is based on; services/city_records.py puts the
two together. Here only `read_part` takes that line: `parse` and `check` are for whole records.
"""

import re
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

NAME = re.compile(r"^[A-Za-z_][A-Za-z0-9_-]{0,59}$")  # the name of a part of a page, as a page writes it
CLOCKS = ("12h", "24h")
LANGUAGE = re.compile(r"[a-z]{2,3}(-[A-Z]{2})?")
MONTH = re.compile(r"[1-9]|1[0-2]")
CURRENCY = re.compile(r"[A-Z]{3}")
WORD_MAX = 80
ALERT_MIN = 3  # a shorter word would be in most headlines
SCRIPT = re.compile(r"[<>`;\\]|\$\{|javascript:|\bon\w+\s*=", re.I)  # nothing a script is made of
HOLES = re.compile(r"\{(\w+)\}")
PATH = re.compile(r"/(?!/)[A-Za-z0-9_./-]*")  # one slash first: two would name another host
ODD = re.compile(r"[\s\\\x00-\x1f\x7f-\x9f]")  # browsers and Python do not agree on these in an address
HOST = re.compile(r"^(?=.{4,253}$)([a-z0-9-]{1,63}\.)+[a-z]{2,24}$")


class RecordError(ValueError):
    """The record holds something a record may not hold."""


def _word(value):
    if not value or len(value) > WORD_MAX or SCRIPT.search(value) or "{" in value or "}" in value:
        raise ValueError("a short plain word is needed")
    return value


def _name(value):
    if not NAME.fullmatch(value):
        raise ValueError("a name of letters, digits, - and _ is needed")
    return value


def _zone(value):
    try:
        ZoneInfo(value)
    except (ZoneInfoNotFoundError, ValueError, OSError):
        raise ValueError("that is not a time zone") from None
    return value


def _clock(value):
    if value not in CLOCKS:
        raise ValueError("12h or 24h is needed")
    return value


def _language(value):
    if not LANGUAGE.fullmatch(value):
        raise ValueError("a language code is needed")
    return value


def _address(value):
    try:
        got = urlsplit(value)
        good = (got.scheme == "https" and site_host(value) and not got.port
                and HOST.match(got.hostname.lower()) and not SCRIPT.search(value))
    except ValueError:  # its own words quote the address
        good = False
    if not good:
        raise ValueError("an ordinary https address with a site name is needed")
    return value


def _template(holes, query=False):
    """Return a check for a path or address that is written with `{hole}` places."""
    def check(value):
        used = HOLES.findall(value)
        if sorted(used) != sorted(holes) or SCRIPT.search(value.replace("{", "").replace("}", "")):
            raise ValueError("it must use " + ", ".join("{%s}" % h for h in holes) + " once each")
        if not query and ("?" in value or "#" in value):
            raise ValueError("no question mark or hash is taken here")
        return value
    return check


def _path(holes):
    inner = _template(holes)

    def check(value):
        filled = HOLES.sub("x", inner(value))
        if not PATH.fullmatch(filled) or ".." in filled.split("/"):
            raise ValueError("a path takes only letters, digits and - _ . / after one slash")
        return value
    return check


def _prefix(value):
    _address(value)
    if not value.endswith("/") or "?" in value or "#" in value:
        raise ValueError("an address ending in a slash, with no query, is needed")
    return value


def _poster(value):
    _address(HOLES.sub("x", value))
    return _template(["id", "n"], query=True)(value)


def _seat(value):
    if value.startswith("/"):
        raise ValueError("the end of an address, with no slash first, is needed")
    _path(["film", "number"])("/" + value)
    return value


def _pair(parts):
    if len(parts) != 2 or not all(_word(part) for part in parts):
        raise ValueError("a pair `word | word` is needed")
    return tuple(parts)


def _month(parts):
    if len(parts) != 2 or not MONTH.fullmatch(str(parts[1])):
        raise ValueError("a pair `word | month number, 1 to 12` is needed")
    return _word(parts[0]), int(parts[1])


def _alert_word(value):
    if len(_word(value)) < ALERT_MIN:
        raise ValueError(f"a word of at least {ALERT_MIN} characters is needed")
    return value


def _currency_words(parts):
    if len(parts) != 2 or not CURRENCY.fullmatch(parts[0]):
        raise ValueError("a pair `code | words` is needed, the code three capital letters")
    return _pair(parts)


def _one_number_each(months):
    """Raise ValueError when a month word is there with two numbers, whatever its capitals."""
    numbers = {}
    for word, number in months:
        if numbers.setdefault(word.lower(), int(number)) != int(number):
            raise ValueError("that month word already has another number")


def site_host(address):
    """Return an address's host in small letters with no leading `www.`, or "" when it has none.

    An address with a login, a backslash, a space or a control character has none: what host it
    means depends on who reads it.
    """
    address = str(address or "")
    try:
        got = urlsplit(address)
        host = got.hostname or ""
    except ValueError:
        return ""
    if ODD.search(address) or "@" in got.netloc:
        return ""
    return host.lower().removeprefix("www.")


def film_link_start(address, film_path):
    """Return how the address of every film to come starts, or "" when there is no way to know.

    It is the scheme and host of `address`, the list of films to come, and then `film_path`
    (coming_soon_film_path) up to its `{film}`.
    """
    try:
        site = urlsplit(str(address or ""))
    except ValueError:
        return ""
    if site.scheme not in ("http", "https") or not site.netloc or not film_path:
        return ""
    before = film_path.partition("{film}")[0]
    return f"{site.scheme}://{site.netloc}{before}"


def _misfit(one, other, rule, shipped):
    """Return the RecordError for two values that do not fit, told by the one the person wrote."""
    if one in shipped:
        one, other = other, one
    whose = "the shipped record's " if other in shipped else ""
    return RecordError(f"{one} does not fit {whose}{other}: {rule}")


def _whole(record, shipped=()):
    """Return a record whose values fit each other, else raise RecordError naming the two."""
    site = record.get("site_url")
    for name in ("order_url_prefix", "coming_soon_url"):
        if not record.get(name):
            continue
        if not site:
            raise RecordError(f"{name} needs site_url beside it")
        if site_host(record[name]) != site_host(site):
            raise _misfit(name, "site_url", "both must be on the same site", shipped)
    words = [site_word.lower() for site_word, _ in record.get("filter", ())]
    if words and str(record.get("format_word", "")).lower() not in words:
        raise _misfit("format_word", "filter",
                      "the default format must be one of the filter's site words", shipped)
    return record


SINGLE = {
    "city": _word, "chain_name": _word,
    "cinema_words": _word,  # what the title prompt calls the cinema, such as "the cinema"
    "site_language": _language, "words_language": _language,
    "site_url": _address, "order_url_prefix": _prefix, "poster_url": _poster,
    "time_zone": _zone, "clock_style": _clock, "format_word": _word,
    "day_tab_testid": _name, "day_iso_attr": _name, "day_active_attr": _name,
    "film_row_testid": _name, "film_text_testid": _name, "poster_attr": _name,
    "showtime_testid": _name, "popup_dismiss_testid": _name,
    "loading_word": _word, "genre_label": _word, "runtime_label": _word,
    "label_prefix": _word, "rating_age_word": _word, "film_code_prefix": _name,
    "data_sites": _name, "data_times": _name, "data_id": _name, "data_start": _name,
    "data_room": _name,
    "film_path": _path(["film"]), "showings_path": _path(["film"]), "seat_path": _seat,
    # the list of films to come, and the page of one film it links to
    "coming_soon_url": _address, "coming_soon_film_path": _path(["film"]),
    "coming_soon_more_word": _word,  # how the words on the button for more films start
    "coming_soon_release_word": _word, "coming_soon_overlay_testid": _name,
    "date_link_word": _word,  # the small word between the parts of a written date
    "film_genre_row_testid": _name, "film_genre_chip_testid": _name,
    "film_synopsis_testid": _name,
}
PAIRS = {"genre": _pair, "rating_phrase": _pair, "room_word": _pair, "filter": _pair,
         "month_word": _month,
         "currency_words": _currency_words}  # what Local News calls the currency with that code
ONCE = ("room_word", "currency_words")  # the pairs that may not repeat
WORDS = {"alert_word": _alert_word}  # a repeating single word: a headline that has it is an alert


def check(record, shipped=()):
    """Run every check on a record dict (as parse would) and return it, else raise RecordError.

    `shipped` names the values a person's own record took from the shipped one, so that a clash
    is told by the setting the person wrote.
    """
    for name, value in record.items():
        try:
            if name in SINGLE:
                SINGLE[name](value)
            elif name in PAIRS:
                for pair in [value] if name in ONCE else value:
                    PAIRS[name](pair)
                if name == "month_word":
                    _one_number_each(value)
            elif name in WORDS:
                for word in value:
                    WORDS[name](word)
            else:
                raise ValueError("that name is not one a record takes")
        except (ValueError, TypeError, AttributeError) as why:
            raise RecordError(f"{name}: {why}") from None
    return _whole(record, shipped)


def parse(text):
    """Return the record as a dict, or raise RecordError naming the line that is not allowed."""
    record, base = read_part(text)
    if base:
        raise RecordError(f"line {base[1]} (based_on): only a person's own record takes it")
    return _whole(record)


def read_part(text):
    """Return an own record's (values, base), each value checked by itself.

    `base` is the `based_on` id as written and its line number, or None. What the values must be
    to each other is not checked: the rest of them may be in the record it is based on.
    """
    record, base = {}, None
    for number, line in enumerate(str(text).splitlines(), start=1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        name, sep, value = (part.strip() for part in line.partition("="))
        if not sep or not NAME.fullmatch(name):
            raise RecordError(f"line {number}: only `name = value` lines are taken")
        if name != "based_on" and not any(name in shape for shape in (SINGLE, PAIRS, WORDS)):
            raise RecordError(f"line {number}: that name is not one a record takes")
        try:
            if name in record or (name == "based_on" and base):
                if name in ONCE or (name not in PAIRS and name not in WORDS):
                    raise ValueError("it is given twice")
            if name == "based_on":
                base = (value, number)
            elif name in SINGLE:
                record[name] = SINGLE[name](value)
            elif name in WORDS:
                record.setdefault(name, []).append(WORDS[name](value))
            else:
                pair = PAIRS[name]([part.strip() for part in value.split("|")])
                if name in ONCE:
                    record[name] = pair
                else:
                    record.setdefault(name, []).append(pair)
                if name == "month_word":
                    _one_number_each(record[name])
        except ValueError as why:
            raise RecordError(f"line {number} ({name}): {why}") from None
    return record, base
