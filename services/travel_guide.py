"""Places to go outside the city centre, from the city's page in the Wikivoyage travel guide.

For the local news card's activities list (services/cartagena_extras.py). The page is asked for
through the guide's public interface (the MediaWiki API, English edition): no key, no account, no
browser. It is free to use under CC BY-SA 4.0, so a list made of it is shown with its credit.

- Which page: the one saved as config.json "local_digest_activities" "url" when that is a page of
  the English guide; else the page of the saved "location" city, never a page that only lists the
  name's meanings, nor one whose own position is far from the city (a namesake elsewhere). Any
  other saved address only says that the list is wanted, and is never opened.
- Which places: what the page lists under "Go next", and under those headings of "Do" that speak
  of beaches, islands, nature and the like. Its "See" part, tours round the town, lessons and
  events are the centre's own and are left out. No city is named in this file.
- What is shown of each: its name and the first sentence on it. Prices, often years old, mostly
  stand further on.

The page is written by the public, so its text is untrusted: it is only listed, as plain text and
without action marks. A page written another way gives fewer places, never a made-up one.
"""

import html
import re
import urllib.parse

import httpx

import features
import settings
from util.action_marks import without_action_marks, without_equals_runs
from util.geo import km_apart

API = "https://en.wikivoyage.org/w/api.php"
SITE = "en.wikivoyage.org"
LICENSE = "CC BY-SA 4.0"
LICENSE_URL = "https://creativecommons.org/licenses/by-sa/4.0/"
HEADERS = {"User-Agent": "LocalNewsCard/1.0 (personal desktop app)"}  # names no one
TIMEOUT_SECONDS = 10
NAMESAKE_KM = 100  # a page whose own position is farther from the city is another place's
TITLE_LIMIT = 160
LONG_LEAD_WORDS = 4  # more words than these before a name are a sentence, not a part of the name

REFUSED_ANSWERS = (403, 429)
OUTSIDE_RE = re.compile(
    r"\b(?:beach|island|nature|outdoor|water|div(?:e|ing)|snorkel|hik|excursion|day trip|wildlife)",
    re.I)

# ---- the page's own way of writing (wikitext) ----
# A search holds up the whole program while it runs, its news included, so no pattern here may
# read the same text again and again, whatever the page holds (T-CTG-25e).
_DROP_RE = re.compile(
    r"<!--(?:(?!<!--|-->).)*-->|<ref[^<>]*/>|<ref[^<>]*>(?:(?!</?ref).)*</ref>", re.S | re.I)
_TAG_RE = re.compile(r"</?[a-z][^<>]*>", re.I)
_LINK_RE = re.compile(r"\[\[(?!\s*(?:File|Image):)(?:[^\[\]|]*\|)?([^\[\]|]*)\]\]", re.I)
_WEB_LINK_RE = re.compile(r"\[(?:https?:)?//[^\s\[\]]+((?:\s[^\[\]]*)?)\]")
_PICTURE_RE = re.compile(r"\[\[\s*(?:File|Image):[^\[\]]*\]\]", re.I)
_OTHER_TEMPLATE_RE = re.compile(r"\{\{(?!\s*(?:see|do|listing|marker)\s*\|)([^{}]*)\}\}", re.I)
_HEADING_RE = re.compile(r"^={2,3}(?!=)[^\n]*", re.M)  # the line; _headings() looks at its end
# One place: a listing, a marker with the words after it, or a line that puts a name in bold.
_PLACE_RE = re.compile(
    r"\{\{\s*(?P<kind>see|do|listing)\s*\|(?P<listing>[^{}]*)\}\}"
    r"|\{\{\s*marker\s*\|(?P<marker>[^{}]*)\}\}(?P<after>[^\n]*)"
    r"|^\*(?!\*)(?P<lead>(?:(?!\{\{|''')[^\n])*)'''(?P<bold>(?:(?!\{\{|''')[^\n])+)'''"
    r"(?P<rest>[^\n]*)", re.I | re.M)
_SENTENCE_END_RE = re.compile(  # not after a short form
    r"(?<!\bSt\.)(?<!\bMt\.)(?<!\bDr\.)(?<!\bapprox\.)(?<!\b[ap]\.m\.)(?<!\bU\.S\.)"
    r"(?<=[.!?])\s+(?=[^\sa-z])")
_TRANSPORT_RE = re.compile(
    r"\s*by (?:bus|boat|car|taxi|train|plane|ferry|bike|bicycle|foot|air|road)\b", re.I)
_DASH_RE = re.compile(r"^\s*[-\u2013\u2014:,]+\s*")


class Refused(Exception):
    """The guide turned the request down."""


class NoPage(Exception):
    """The guide has no page for the saved city."""


def _get(params):
    """Ask the guide once. Tests put their own answer in this one's place."""
    return httpx.get(API, params=params, headers=HEADERS, timeout=TIMEOUT_SECONDS)


def _page(title):
    """The guide's page of that title, or None when there is none."""
    answer = _get({
        "action": "query", "titles": title, "redirects": 1, "format": "json", "formatversion": 2,
        "prop": "revisions|coordinates|pageprops", "rvprop": "content", "rvslots": "main",
        "ppprop": "disambiguation"})
    if answer.status_code in REFUSED_ANSWERS:
        raise Refused(f"the guide answered {answer.status_code}")
    answer.raise_for_status()
    page = answer.json()["query"]["pages"][0]
    return None if "missing" in page or "invalid" in page else page


def _saved_title():
    """The title of the page saved in the settings; "" when that is no page of this guide."""
    try:
        parts = urllib.parse.urlsplit(settings.LOCAL_DIGEST_ACTIVITIES_URL)
    except ValueError:
        return ""
    if (parts.hostname or "").lower() != SITE or not parts.path.startswith("/wiki/"):
        return ""
    return urllib.parse.unquote(parts.path[len("/wiki/"):]).replace("_", " ").strip()


def _titles(place):
    """The titles a city's page may have, the surest first."""
    city, region, country = (
        " ".join(re.sub(r"[|#<>\[\]{}]", " ", str(place.get(key) or "")).split())
        for key in ("city", "region", "country"))
    if not city:
        return []
    titles = [f"{city} ({country})"] if country else []
    titles += [f"{city}, {region}", f"{city} ({region})"] if region else []
    return [*titles, city]


def _is_elsewhere(page, place):
    """True for a namesake far away; a page or a city without a position is never that."""
    spots = page.get("coordinates") or []
    here = (place.get("latitude"), place.get("longitude"))
    if not spots or None in here:
        return False
    return km_apart(here, (spots[0]["lat"], spots[0]["lon"])) > NAMESAKE_KM


def wanted():
    """What the page is chosen by; a list made for another answer is another city's."""
    place = features.location()
    return (settings.LOCAL_DIGEST_ACTIVITIES_URL,
            *(place.get(key) for key in ("city", "region", "country", "latitude", "longitude")))


def _find_page():
    """The page to read; NoPage when the guide has none for the city."""
    saved = _saved_title()
    if saved:
        page = _page(saved)
        if page:
            return page
        raise NoPage(saved)
    place = features.location()
    for title in _titles(place):
        page = _page(title)
        if (page and "disambiguation" not in (page.get("pageprops") or {})
                and not _is_elsewhere(page, place)):
            return page
    raise NoPage("no page for the saved city")


def _unit(found):
    """{{km|45}} or {{convert|45|km|mi}} in words ("45 km"); any other template is left out."""
    name, _, value = found.group(1).partition("|")
    if name.strip().lower() == "convert":
        value, _, rest = value.partition("|")
        name = rest.partition("|")[0].strip()
        if not name[:1].isalpha() or name in ("to", "and", "by"):
            return ""  # a range or a size, not one measure
    return f"{value.strip()} {name.strip()}" if re.fullmatch(r"\s*[\d.,]+\s*", value) else ""


def _flat(text):
    """The page's text without comments, pictures, tags and links; only places stay templates."""
    text = html.unescape(_TAG_RE.sub("", _DROP_RE.sub("", text)))
    for pattern, new in ((_LINK_RE, r"\1"), (_WEB_LINK_RE, r"\1"), (_PICTURE_RE, "")):
        text = pattern.sub(new, text)
    for _ in range(5):  # a template in a template: from the inside out
        text, changed = _OTHER_TEMPLATE_RE.subn(_unit, text)
        if not changed:
            break
    return text


def _headings(text):
    """(how many "=", the name, where it starts, where it ends) of each heading of level 2 or 3."""
    for found in _HEADING_RE.finditer(text):
        line = found.group().rstrip()
        marks = line[:len(line) - len(line.lstrip("="))]
        name = line[len(marks):-len(marks)].strip()
        if name and line.endswith(marks):
            yield len(marks), name, found.start(), found.end()


def _sections(text):
    """(the heading, whether it is "Go next", its text) for each part outside the centre."""
    heads = list(_headings(text))
    top = ""
    for (level, name, _, start), after in zip(heads, [*heads[1:], None]):
        if level == 2:
            top, inner = name.casefold(), ""
        else:
            inner = name
        if top == "go next" or (top == "do" and OUTSIDE_RE.search(inner)):
            yield name, top == "go next", text[start:after[2] if after else len(text)]


def _plain(text):
    """One line of plain text, harmless to whoever reads it."""
    text = " ".join(re.sub(r"'{2,}", "", text).split())
    return without_action_marks(without_equals_runs(text))


def _fields(body):
    """{"name": ..., "content": ...} of a listing or a marker."""
    pairs = (part.partition("=") for part in body.split("|"))
    return {key.strip().lower(): value.strip() for key, _, value in pairs}


def _name_and_words(found):
    """(the place's name, what the page says of it) for one match of _PLACE_RE; ("", "") for none.

    The words after a name that go on in its sentence keep it: "Playa Clara is a beach"."""
    if found["bold"] is None:
        fields = _fields(found["marker"] or found["listing"])
        kind = (found["kind"] or "").lower()
        if kind not in ("see", "do") and fields.get("type", "").lower() not in ("see", "do"):
            return "", ""  # a place to eat, to sleep or to leave from
        name = _plain(fields.get("name", ""))
        if kind:
            return name, _DASH_RE.sub("", _plain(fields.get("content", "")))
        words = _plain(found["after"])
    else:
        lead, name, words = (_plain(found[part]) for part in ("lead", "bold", "rest"))
        if len(lead.split()) > LONG_LEAD_WORDS:
            joined = "" if re.match(r"[,.;:!?)]", words) else " "
            return name, f"{lead} {name}{joined}{words}"
        name = f"{lead} {name}".strip()
    if _DASH_RE.match(words):
        return name, _DASH_RE.sub("", words)
    return name, f"{name} {words}" if words[:1].islower() else words


def _title(name, words):
    """A place's line on the card: its name and the first sentence on it, cut at a word."""
    first = _SENTENCE_END_RE.split(words, maxsplit=1)[0]
    if re.search(r"\w", first) is None:
        line = name
    else:
        line = first if first.startswith(f"{name} ") else f"{name}: {first}"
    line = _plain(line)  # again: the two parts together may make a mark that neither holds
    if len(line) <= TITLE_LIMIT:
        return line
    room = TITLE_LIMIT - len("...")
    return (line[:room + 1].rpartition(" ")[0] or line[:room]) + "..."


def read(limit):
    """{"items": [{"title", "url"}], "page_url"}: at most `limit` places outside the centre.

    No items when the page lists none. Raises Refused, NoPage, or what httpx or an answer of
    another shape raises; the caller says so on the card."""
    page = _find_page()
    title = urllib.parse.quote(page["title"].replace(" ", "_"), safe="_(),")
    page_url = f"https://{SITE}/wiki/{title}"
    items, seen = [], set()
    for heading, is_next, text in _sections(_flat(page["revisions"][0]["slots"]["main"]["content"])):
        link = f"{page_url}#{urllib.parse.quote(heading.replace(' ', '_'), safe='_(),')}"
        for found in _PLACE_RE.finditer(text):
            bold = found["bold"]
            if bold and (not is_next or _TRANSPORT_RE.match(bold)):
                continue  # how to get there ("By boat"), as all lines in bold under "Do" are
            name, words = _name_and_words(found)
            if re.search(r"\w", name) and name.casefold() not in seen:
                seen.add(name.casefold())
                items.append({"title": _title(name, words), "url": link})
    return {"items": items[:limit], "page_url": page_url}
