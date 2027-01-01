"""Official water, power and gas notices from the one alert page the person saved (CL-395).

Both Local News cards read them here: services/digest.py for this app's own card, and
services/city_digest.py for the installer's. The address is the setting "utility_alerts_url" (a web
page or a news feed), saved in Settings; with none saved nothing is asked. A line of the page is a
notice when it names a service and a cut in it, and is not a standing link ("Report an outage"),
good news or a day that has passed. The page is untrusted data: its words are shown, never obeyed.

A page that draws itself with scripts gives no lines here, so an empty answer is told as "none was
found on the page", never as "there are none". Nothing here raises: a failed read is only a note.
"""

import html.parser
import logging
import re
import threading
import time
import xml.etree.ElementTree as ET

import httpx

from services import city_digest
from util.logutil import warn_once
from util.safe_feed import read_xml

log = logging.getLogger("assistant.utility_alerts")

SETTING = "utility_alerts_url"
KEEP_SECONDS = 15 * 60
FAIL_KEEP_SECONDS = 60
READ_SECONDS = 8  # for each wait on the site, and for the text of the page
WHOLE_SECONDS = 12  # for the site and the reading together
PAGE_BYTES = 3_000_000
LINES_MAX = 5
WHOLE_LINE = 200  # a longer block gives only its sentence that names the cut
SENTENCE_MAX = 400
# a broken or hostile page never keeps the card waiting: what one line, one page and the tags hold
LINE_MAX, PAGE_LINES, DEPTH_MAX = 2000, 5000, 50
FEED_DATED_DAYS = 60  # a feed title that names its day may have been written long before it

UNREAD = "Your water, power and gas alert page could not be read just now."
NONE_FOUND = ("No water, power or gas notice was found on the alert page you saved. Open the page "
              "itself to be sure.")

_UTILITY = re.compile(
    r"\b(?:water|power|electric\w*|gas|energy"
    r"|agua|acueducto|luz|energ[ií]a|el[eé]ctric\w*"
    r"|eau|[ée]lectricit[ée]|courant|gaz|[áa]gua|g[áa]s"
    r"|acqua|corrente|elettric\w*|luce|elektriciteit)\b"
    r"|wasser|\bstrom|stroom|\bgas(?:ausfall|sperrung|versorgung|storing)", re.I)
# a company's own page often says only "the service": it counts when no other service is named
_SERVICE = re.compile(r"\b(?:service|supply|servicio|suministro|servi[çc]o|servizio)\b", re.I)
_OTHER_SERVICE = re.compile(
    r"\b(?:internet|web ?site|site|online|tele(?:phone|f)\w*|phone|cable|tv|bus|train|metro|trash"
    r"|garbage|waste|recycling|collection|parking|mail|aseo|basuras?|recolecci[oó]n|transporte)\b",
    re.I)
_CUT = re.compile(
    r"\b(?:outages?|blackouts?|interrupt\w*|shut[- ]?offs?|shut ?downs?|shut off|turned off"
    r"|(?:be|is|are) (?:shut|off|out|down)|suspen\w*|failures?(?! to\b)|main breaks?"
    r"|(?:water|power|gas|electricity|supply|service) cuts?|boil"
    r"|without (?:water|power|gas|electricity)|disruptions?"
    r"|cortes?|interrup\w*|racionamientos?|apag[oó]n\w*|sin (?:agua|luz|gas|energ[ií]a|servicio)"
    r"|coupures?|pannes?|sans (?:eau|courant|gaz|[ée]lectricit[ée])"
    r"|apag[ãa]o|falta de|sem (?:[áa]gua|luz|energia|g[áa]s)"
    r"|interruzion\w*|guast\w*|sospension\w*|senza (?:acqua|luce|gas|corrente)"
    r"|onderbrek\w*|zonder (?:water|stroom|gas))\b"
    r"|ausfall|abschaltung|unterbrech|unterbroch|storing\b|uitval\b", re.I)
# "no water" is a cut; "no water outages" is good news
_NONE_LEFT = re.compile(
    r"\bno (?:water|power|gas|electricity)\b(?! (?:(?:service|supply) )?"
    r"(?:outage|interruption|cut|shut|disruption|failure|main))"
    r"|\bno (?:hay|habr[áa]|tendr[áa]n?|tienen?) (?:(?:el )?(?:servicio|suministro) de )?"
    r"(?:agua|luz|gas|energ[ií]a)\b"
    r"|\bkein(?:en)? (?:wasser|strom|gas)\b|\bgeen (?:water|stroom|gas)\b", re.I)
_STANDING = re.compile(
    r"^\W*(?:report(?:e|ar)?|view|see|check|find|learn|sign up|get|pay|track|how|what|why|who|contact"
    r"|call|if you|prepar\w+|consult\w*|c[oó]mo|qu[eé]|conozca|pag(?:ue|ar)|signal\w+|comment"
    r"|subscribe|suscr[ií]\w+|download|descargue|sorry|melden|come|segnala\w*|comunicar|hoe)\b"
    r"|\b(?:unpaid|overdue|past due|non-?payment|falta de pago|no pago|impago\w*)\b", re.I)
_LINK_END = re.compile(r"\b(?:maps?|mapa|carte|karte|mappa|kaart|faqs?|tips|safety|app)\W*$", re.I)
LINK_WORDS = 6  # a line that ends in "map" or "tips" is a link when it has no more words
_NO_CUT = re.compile(
    r"\bno (?:\w+ ){0,4}(?:outages?|interruptions?|cuts?|shut[- ]?offs?)\b"
    r"|\bno (?:hay|se (?:reportan|presentan|registran))\b"
    r"|\bsin (?:cortes|interrupciones|suspensiones|novedad\w*)\b"
    r"|\b(?:aucune?|keine?|nenhuma?|nessun\w*|geen)\b", re.I)
_DONE = re.compile(
    r"\b(?:restored|resolved|is over|has ended|cancell?ed|(?:restablecid|restaurad|cancelad)[oa]s?"
    r"|r[ée]tablie?|behoben|verholpen|ripristinat[oa]|restabelecid[oa])\b", re.I)
_NOT_YET = re.compile(  # "until power is restored" is a cut that goes on
    r"\b(?:until|till|will|be|expected|not|once|when|before|hasta|ser[áa]n?|cuando|no|jusqu\w*|sera"
    r"|bis|wird|noch|fino|sar[àa]|tot|wordt|at[ée])\b", re.I)
_POSTED = (r"(?:last )?(?:posted|published|updated|issued|publicad[oa]|actualizad[oa]|publi[ée]e?"
           r"|ver[öo]ffentlicht|geplaatst|pubblicat[oa])\s*(?:on|el|le|am|op|il)?\W*")
_POSTED_BEFORE = re.compile(r"\b" + _POSTED + r"$", re.I)
_YEAR_FIRST = re.compile(r"\b(20\d\d)-(\d\d?)-(\d\d?)(?!\d)")
_DAY_OR_MONTH_FIRST = re.compile(r"\b(\d\d?)([/.-])(\d\d?)\2(20\d\d)\b")
_MONTHS = ("January February March April May June July August September October November "
           "December").split()
# a line of these words alone is a heading or a menu line: it names no place, day or cause
_GENERAL = frozenset(
    "water power electric electrical electricity gas energy service services supply outage outages "
    "blackout blackouts interruption interruptions shut off offs shutoff shutoffs suspension "
    "suspensions cut cuts disruption disruptions planned scheduled current active unplanned "
    "emergency notice notices alert alerts information info center centre and or the of in to a "
    "agua luz energía energia eléctrica electrica eléctrico electrico servicio servicios "
    "suministro corte cortes interrupción interrupcion interrupciones suspensión suspensiones "
    "programado programados programada programadas aviso avisos alerta alertas información "
    "informacion de del la el los las por y o en eau électricité gaz coupure coupures "
    "interruptions prévues wasser strom stromausfall stromausfälle água gás interrupção "
    "interrupções programadas acqua corrente interruzione interruzioni storing storingen".split())
_BLOCKS = frozenset(
    "address article aside blockquote body br caption dd details div dl dt figcaption figure "
    "h1 h2 h3 h4 h5 h6 header hr li main ol option p pre section summary table tbody tfoot thead "
    "tr ul".split())
_LEFT_OUT = frozenset("script style noscript template nav footer select button svg title".split())

_kept = {}  # {address: (until, answer)}, one address at a time
_lock = threading.Lock()


class _Lines(html.parser.HTMLParser):
    """The visible text of a page, one line for each heading, list line, table row or paragraph."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.lines, self._now, self._out = [], [], []

    def _end_line(self):
        text = city_digest.plain_text("".join(self._now)[:LINE_MAX])
        self._now = []
        if text and len(self.lines) < PAGE_LINES:
            self.lines.append(text)

    def handle_starttag(self, tag, attrs):
        if tag in _LEFT_OUT and len(self._out) < DEPTH_MAX:
            self._out.append(tag)
        if tag in _BLOCKS:
            self._end_line()
        elif tag in ("td", "th"):
            self._now.append(" ")

    def handle_startendtag(self, tag, attrs):
        if tag in _BLOCKS:
            self._end_line()

    def handle_endtag(self, tag):
        if tag in self._out:  # one left open inside it ends with it
            del self._out[self._out.index(tag):]
        if tag in _BLOCKS:
            self._end_line()

    def handle_data(self, data):
        if not self._out:
            self._now.append(data)

    def close(self):
        super().close()
        self._end_line()


def _fetch(url):
    """Return (the page's bytes, its character set or ""); raises when it is late or too large."""
    end, body = time.monotonic() + READ_SECONDS, b""
    with httpx.stream("GET", url, timeout=READ_SECONDS, follow_redirects=True) as answer:
        answer.raise_for_status()
        for part in answer.iter_bytes():
            body += part
            if len(body) > PAGE_BYTES:
                raise ValueError("the alert page is too large")
            if time.monotonic() > end:
                raise ValueError("the alert page took too long")
        return body, answer.charset_encoding or ""


def _page_text(body, charset):
    said = re.search(rb"<meta[^>]{0,200}charset=[\"']?([\w-]+)", body[:4096], re.I)
    for name in (charset, said and said.group(1).decode("ascii", "ignore")):
        try:
            if name:
                return body.decode(name, "replace")
        except LookupError:  # a character set Python does not know
            continue
    return body.decode("utf-8", "replace")


def _is_notice(line):
    none_left = _NONE_LEFT.search(line)
    if not (none_left or _CUT.search(line)):
        return False
    if not _UTILITY.search(line) and (_OTHER_SERVICE.search(line) or not _SERVICE.search(line)):
        return False
    if _STANDING.search(line) or (_NO_CUT.search(line) and not none_left):
        return False
    words = re.findall(r"\w+", line.lower())
    if len(words) <= LINK_WORDS and _LINK_END.search(line):
        return False
    if _DONE.search(line) and not _NOT_YET.search(line):
        return False
    return any(word not in _GENERAL for word in words)


def _notice_in(line):
    """Return the line, or the first sentence of a long one, that is a notice; "" for none."""
    parts = [line] if len(line) <= WHOLE_LINE else re.split(r"(?<=[.!?])\s+", line)
    return next((part[:SENTENCE_MAX] for part in parts if _is_notice(part[:SENTENCE_MAX])), "")


def _day_in_words(year, month, day):
    return f"{day} {_MONTHS[month - 1]} {year}" if 1 <= month <= 12 and 1 <= day <= 31 else ""


def _dates_in_words(text):
    """Write the all-number dates with a month's name, as the date rule reads them.

    Where the day and the month cannot be told apart the later of the two days counts.
    """
    def year_first(match):
        return _day_in_words(*map(int, match.groups())) or match.group()

    def year_last(match):
        one, two, year = int(match.group(1)), int(match.group(3)), int(match.group(4))
        day, month = min((one, two), (two, one), key=lambda pair: (pair[1] > 12, -pair[1]))
        return _day_in_words(year, month, day) or match.group()

    return _DAY_OR_MONTH_FIRST.sub(year_last, _YEAR_FIRST.sub(year_first, text))


def _has_passed(notice):
    """Tell whether the day in a notice's own words has passed.

    A date that opens the line or follows "posted" says when it was written, not when the cut is,
    so it is not judged; the person sees it in the notice.
    """
    text = _dates_in_words(notice)
    for _, rx in city_digest._DATE_RES:
        for match in reversed(list(rx.finditer(text))):
            before = text[:match.start()]
            if not re.search(r"\w", before) or _POSTED_BEFORE.search(before):
                text = before + text[match.end():]
    return city_digest.is_past(text)


def _notices(lines):
    """Return the notices of a page's lines whose day has not passed, each once."""
    found = []
    for line in lines:
        notice = _notice_in(line)
        if not notice or _has_passed(notice):
            continue
        notice = city_digest._clean(notice)
        if notice not in found:
            found.append(notice)
            if len(found) == LINES_MAX:
                break
    return found

def _feed_days(title):
    """Return how old a feed title may be: longer when it names the day of the cut itself."""
    dated = city_digest._dates_named(_dates_in_words(title[:SENTENCE_MAX]))
    return FEED_DATED_DAYS if dated else city_digest.NEWS_MAX_AGE_DAYS


def _feed_lines(body):
    """Return a news feed's titles that are not old, or None when the text is no feed."""
    if not re.match(rb"(?:\xef\xbb\xbf)?\s*<(?:\?xml|rss|feed)\b", body[:200]):
        return None
    try:
        root = read_xml(body)
    except ET.ParseError:
        return None
    if root.tag.rpartition("}")[2] not in ("rss", "feed"):
        return None  # a web page written as XML
    return [title[:LINE_MAX] for title, _, stamp in city_digest.parse_feed(body)
            if title and not city_digest._too_old(stamp, _feed_days(title))]


def _page_notices(url):
    body, charset = _fetch(url)
    lines = _feed_lines(body)
    if lines is None:
        page = _Lines()
        page.feed(_page_text(body, charset))
        page.close()
        lines = page.lines
    return _notices(lines)


def _in_time(work):
    """Return what work() gives, or raise when it fails or takes longer than WHOLE_SECONDS.

    A late one is left behind: the site's own waits and the limits above end it.
    """
    got = {}

    def run():
        try:
            got["answer"] = work()
        except Exception as e:  # boundary: raised again below, in the caller's thread
            got["error"] = e

    worker = threading.Thread(target=run, daemon=True)
    worker.start()
    worker.join(WHOLE_SECONDS)
    if "error" in got:
        raise got["error"]
    if "answer" not in got:
        raise TimeoutError("the alert page took too long")
    return got["answer"]


def _read(url, cfg):
    notices = _in_time(lambda: _page_notices(url))
    place = city_digest.place(cfg)
    # with no country saved the language is not known: the translator leaves English as it is
    lang = place["lang"] if place["country_code"] else "unknown"
    told = city_digest.translate_pairs([(line, "") for line in notices], lang)
    found = list(dict.fromkeys(line for line, _ in told))
    return {"lines": found, "note": "" if found else NONE_FOUND}


def address(cfg):
    """Return the saved address of the alert page, or "" when none that can be read is saved."""
    return city_digest.safe_link(cfg.get(SETTING))


def read(cfg=None):
    """Return {"lines": the official notices, "note": why there are none, or ""}; never raises."""
    cfg = city_digest._cfg() if cfg is None else cfg
    url = address(cfg)
    if not url:
        return {"lines": [], "note": ""}
    with _lock:  # the two cards never ask the site at the same time
        until, answer = _kept.get(url, (0, None))
        if answer is None or time.monotonic() >= until:
            keep = KEEP_SECONDS
            try:
                answer = _read(url, cfg)
            except Exception as e:  # boundary: a strange page never takes the rest of the card away
                warn_once(log, "the water, power and gas alert page", e)
                answer, keep = {"lines": [], "note": UNREAD}, FAIL_KEEP_SECONDS
            _kept.clear()
            _kept[url] = (time.monotonic() + keep, answer)
        return {"lines": list(answer["lines"]), "note": answer["note"]}
