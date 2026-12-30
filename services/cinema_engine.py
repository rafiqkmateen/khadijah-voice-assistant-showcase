"""The one cinema reader: a page's films and showings, read the way a visitor sees them.

Nothing here names a city, a chain or a language. Every such value comes from a city record
(services/cinema_record.py): the page's own part names, its field labels and words, its clock
style and time zone, its addresses. The record's names reach the page only as data handed to a
fixed page script (never joined into script text), and its addresses are checked here before any
is used. The page reader is `Reader(record)`; it never opens a browser itself. In Theaters
(services/cinema.py) and Coming Soon (services/coming_soon.py) open the pages; the first picks
the record and lays the saved settings over it, for both.
"""

import json
import logging
import re
import unicodedata
from datetime import date, datetime, time, timezone
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

from services import cinema_record

log = logging.getLogger("assistant.cinema")

DATE_KEY = re.compile(r"^\d{4}-\d{2}-\d{2}$")
ID_CHARS = "[A-Za-z0-9_-]+"
SHOWING_ID = re.compile(r"^\d{1,8}-\d{1,8}$")  # the number of one showing: only digits and a dash
UUID = "[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"
# what a page of showings cannot be read without
NEEDED = ("day_tab_testid", "day_iso_attr", "day_active_attr", "film_row_testid",
          "film_text_testid", "showtime_testid")
# what a list of films to come cannot be read without: the links, and the genres it is kept by
COMING_SOON_NEEDED = ("coming_soon_film_path", "film_genre_chip_testid")
CLOCK_12 = re.compile(r"\s*(\d{1,2}):(\d{2})\s*([AaPp])\.?[Mm]\.?\s*")
CLOCK_24 = re.compile(r"\s*(\d{1,2}):(\d{2})\s*")
UTC_STAMP = "%Y-%m-%dT%H:%M:%S.000Z"

# Runs in the page, with the record's names as the one argument `a`: the selected date and one
# entry per film row on it. A redesigned page finds no rows, which shows as an empty card, never
# as wrong times. The showing buttons carry only a clock time, a room and a label.
EXTRACT_JS = r"""
a => {
    const txt = e => (e ? e.textContent.trim() : '');
    const q = (root, id) => [...root.querySelectorAll('[data-testid="' + id + '"]')];
    const day = [...document.querySelectorAll('[data-testid="' + a.tab + '"]')]
        .find(t => t.getAttribute(a.active) === 'true');
    const rows = q(document, a.row).map(f => {
        const box = q(f, a.text)[0];
        const h2 = box ? box.querySelector('h2') : null;
        const info = h2 ? h2.nextElementSibling : null;
        const synopsis = info ? info.nextElementSibling : null;
        const fields = {};
        if (box) {
            for (const d of box.querySelectorAll('dl > div')) {
                fields[txt(d.querySelector('dt')).replace(/:$/, '').toLowerCase()] = txt(d.querySelector('dd'));
            }
        }
        const pic = a.poster ? f.querySelector('img[' + a.poster + ']') : null;
        return {
            poster_src: pic ? pic.currentSrc || pic.src || '' : '',
            path: h2 && h2.querySelector('a') ? h2.querySelector('a').getAttribute('href') || '' : '',
            spanish: txt(h2),
            english: txt(info && info.querySelector('p')),
            rating: txt(info && info.querySelector('span')),
            synopsis: synopsis && synopsis.tagName === 'P' ? txt(synopsis) : '',
            genre: fields[a.genre] || '',
            runtime: fields[a.runtime] || '',
            shows: q(f, a.chip).map(b => {
                const spans = b.querySelectorAll('span');
                return { label: b.getAttribute('aria-label') || '', time: txt(spans[0]), room: txt(spans[1]) };
            }),
        };
    });
    return { day: day ? day.getAttribute(a.iso) || '' : '', loading: !!a.loading && document.body.innerText.includes(a.loading), rows };
}
"""
SELECTED_JS = (
    "a => { const t = [...document.querySelectorAll('[data-testid=\"' + a.tab + '\"]')]"
    ".find(e => e.getAttribute(a.active) === 'true'); return !!t && t.getAttribute(a.iso) === a.key; }"
)

# The list of films to come. These four take the names of coming_soon_args() as `a`; a blank name
# finds nothing. MORE_JS presses the button for more films once and says whether there was one.
MORE_JS = (
    "a => { if (!a.more) return false; const b = [...document.querySelectorAll('main button')]"
    ".find(x => x.innerText.trim().toLowerCase().startsWith(a.more.toLowerCase())); "
    "if (b) b.click(); return !!b; }"
)
COUNT_JS = (
    "a => document.querySelectorAll('main article a[href^=\"' + a.start + '\"]').length"
)
# One entry per film card in the list as it stands. A page with no such cards gives no films; one
# whose cards are laid out anew may still give them, with a field wrong or blank. The overlay holds
# the rating, the running time and, on some pages, the date. `lines` is the link's title and
# paragraphs in reading order, for list_films() to tell the date and the other title by.
LIST_JS = r"""
a => [...document.querySelectorAll('main article')].map(w => {
    const link = w.querySelector('a[href^="' + a.start + '"]');
    const txt = e => (e ? e.textContent.trim() : '');
    const spans = [...w.querySelectorAll('[data-testid="' + a.overlay + '"] span')].map(txt);
    const pic = (a.poster ? w.querySelector('img[' + a.poster + ']') : null)
        || w.querySelector('img');
    return {
        poster_src: pic ? pic.currentSrc || pic.src || '' : '',
        path: link ? link.getAttribute('href') || '' : '',
        title: txt(link && link.querySelector('h3')),
        spanish: txt(link && link.querySelector('p')),
        rating: spans[0] || '',
        runtime: spans[1] || '',
        release: spans[2] || '',
        lines: [...(link ? link.querySelectorAll('h3, p') : [])].map(e => [e.tagName, txt(e)]),
    };
}).filter(f => f.path);
"""
# One film's own page: the running time is the last words of the genre row that are no genre.
DETAIL_JS = r"""
a => {
    const txt = e => (e ? e.textContent.trim() : '');
    const row = document.querySelector('[data-testid="' + a.genre_row + '"]');
    const last = row && row.lastElementChild && !row.lastElementChild.dataset.testid
        ? txt(row.lastElementChild) : '';
    return {
        synopsis: txt(document.querySelector('[data-testid="' + a.synopsis + '"] p')),
        runtime: last.replace(/^[\u00b7\s]+/, ''),
        genres: [...document.querySelectorAll('[data-testid="' + a.genre_chip + '"]')].map(txt),
    };
}
"""


def _fold(text):
    """Return text in lower case with its accents taken off."""
    parts = unicodedata.normalize("NFKD", str(text))
    return "".join(c for c in parts if not unicodedata.combining(c)).lower()


def _split(template, hole):
    """Return the parts of a template either side of one `{hole}`."""
    before, _, after = template.partition("{" + hole + "}")
    return before, after


def utc(iso):
    """A page timestamp ("2026-10-11T00:45:00.000Z") as an aware UTC datetime, or None."""
    try:
        when = datetime.fromisoformat(str(iso).replace("Z", "+00:00"))
    except ValueError:
        return None
    return when if when.tzinfo else when.replace(tzinfo=timezone.utc)


def _zone(name):
    """Return the zone with that name; UTC when it is blank or nobody knows it.

    That UTC is Python's own: ZoneInfo("UTC") needs zone data, which a computer may not have.
    """
    try:
        return ZoneInfo(name) if name else timezone.utc
    except (KeyError, ValueError, OSError):
        return timezone.utc


def clock_window(window):
    """Return (first, last) as clock times for a pair of "HH:MM" words, None for a blank end.

    None is an open window. A ValueError when a word is no clock time, or the last is not after
    the first.
    """
    if window is None:
        return None, None
    if not isinstance(window, (tuple, list)) or len(window) != 2:
        raise ValueError("a time window needs a start and an end")
    first, last = (_clock_time(word) for word in window)
    if first is not None and last is not None and last <= first:
        raise ValueError("a time window must end after it starts")
    return first, last


def _clock_time(word):
    if not str(word or "").strip():
        return None
    match = CLOCK_24.fullmatch(str(word))
    try:
        return time(int(match.group(1)), int(match.group(2)))
    except (AttributeError, ValueError):  # not in that form, or no such time
        raise ValueError("a time window takes clock times such as 18:30") from None


class Reader:
    """Reads one cinema's page data, as its record says."""

    def __init__(self, record, *, site_url=None, order_url_prefix=None, format_word=None,
                 time_zone=None, coming_soon_url=None, city_record=None):
        """Take a record read by cinema_record.parse, and the saved settings to lay over it.

        None leaves the record's value and "" means none. They are laid on after the record's
        check: a saved page may be what a record may not, such as an http address.
        `city_record` is the city record in use as it was found, None when there is none and
        `record` only lends its part names. It is kept for who made the reader, and not read here.
        """
        self.city_record = city_record
        laid = {"site_url": site_url, "order_url_prefix": order_url_prefix,
                "format_word": format_word, "time_zone": time_zone,
                "coming_soon_url": coming_soon_url}
        self.rec = {**cinema_record.check(dict(record)),  # one that skipped parse is checked too
                    **{name: value for name, value in laid.items() if value is not None}}
        self.zone = _zone(self.rec.get("time_zone"))
        self.prefix = self.rec.get("order_url_prefix", "")
        self.format_word = str(self.rec.get("format_word", "")).strip().lower()
        before, after = _split(self.rec.get("film_path", "/{film}"), "film")
        self._film_path = re.compile(re.escape(before) + "(" + ID_CHARS + ")" + re.escape(after))
        before, after = _split(self.rec.get("showings_path", "/{film}"), "film")
        self._code = re.compile("^" + re.escape(self.rec.get("film_code_prefix", "")) + r"\d+$")
        self._showings_path = re.compile(
            "^" + re.escape(before) + "(" + self._code.pattern[1:-1] + ")" + re.escape(after) + "$")
        self._genres = {a.lower(): b for a, b in self.rec.get("genre", [])}
        self._phrases = [(a.lower(), b) for a, b in self.rec.get("rating_phrase", [])]
        word = self.rec.get("rating_age_word")
        self._age = re.compile(r"(\d+)\s*" + re.escape(_fold(word)), re.I) \
            if word else None
        room = self.rec.get("room_word")
        self._room = (re.compile(r"\b" + re.escape(room[0]) + r"\b", re.I), room[1]) if room else None
        self._poster = self._poster_pattern(self.rec.get("poster_url"))
        path = self.rec.get("coming_soon_film_path", "")
        self._soon_before, after = _split(path, "film")
        self._soon_start = cinema_record.film_link_start(self.rec.get("coming_soon_url"), path)
        self._soon_path = re.compile(re.escape(self._soon_before) + ID_CHARS + re.escape(after))
        self._months = {word.lower(): number for word, number in self.rec.get("month_word", [])}
        self._release = self._release_pattern()
        word = str(self.rec.get("coming_soon_release_word", "")).lower()
        self._release_word = (re.compile(re.escape(word) + r"(?![^\W\d])")  # a digit may follow
                              if word else None)

    def _release_pattern(self):
        """Return the pattern of a written release date in the record's words; None without months.

        The release word may stand before it, and the small word before the month and the year.
        """
        if not self._months:
            return None
        word, link = (re.escape(str(self.rec.get(name, "")).lower())
                      for name in ("coming_soon_release_word", "date_link_word"))
        lead = rf"(?:{word}:?\s*)?" if word else ""
        small = rf"(?:{link}\s+)?" if link else ""
        months = "|".join(re.escape(m) for m in sorted(self._months, key=len, reverse=True))
        return re.compile(rf"\s*{lead}(\d{{1,2}})\s+{small}({months})\.?\s+{small}(\d{{4}})")

    @staticmethod
    def _poster_pattern(template):
        if not template:
            return None
        out = ""
        for part in re.split(r"(\{id\}|\{n\})", template):
            out += (f"({UUID})" if part == "{id}" else r"\d{2,4}" if part == "{n}"
                    else re.escape(part))
        return re.compile(out)

    # ---- the clock and the calendar, by the cinema's own zone ----

    def chip_start(self, key, clock):
        """A date key and a page clock time (the cinema's own) as a UTC timestamp, else ""."""
        style = CLOCK_24 if self.rec.get("clock_style") == "24h" else CLOCK_12
        match = style.fullmatch(str(clock))
        if not match or not DATE_KEY.fullmatch(str(key)):
            return ""
        hour = int(match.group(1))
        if style is CLOCK_12:
            hour = hour % 12 + (12 if match.group(3).lower() == "p" else 0)
        try:
            local = datetime.strptime(key, "%Y-%m-%d").replace(
                hour=hour, minute=int(match.group(2)), tzinfo=self.zone)
        except ValueError:
            return ""
        return local.astimezone(timezone.utc).strftime(UTC_STAMP)

    def local_date(self, when):
        """The cinema's calendar date at a UTC moment."""
        return when.astimezone(self.zone).date()

    def when_word(self, key, now_utc):
        """'today', 'tomorrow' or 'later' for a date key, by the cinema's own calendar."""
        days = (datetime.strptime(key, "%Y-%m-%d").date() - self.local_date(now_utc)).days
        return "today" if days == 0 else "tomorrow" if days == 1 else "later"

    # ---- words in the person's language ----

    def genre(self, raw):
        """Each comma-separated genre in the record's words, else as the page wrote it."""
        parts = [p.strip() for p in str(raw).split(",") if p.strip()]
        return ", ".join(self._genres.get(p.lower(), p) for p in parts)

    def rating(self, raw):
        """The page's rating line as an age or a record phrase, else as the page wrote it."""
        match = self._age.search(_fold(raw)) if self._age else None
        if match:
            return match.group(1) + "+"
        low = raw.lower()
        for source, words in self._phrases:
            if source in low:
                return words
        return raw

    def room(self, raw):
        """A room name with the record's room word turned into the person's."""
        if self._room:
            raw = self._room[0].sub(self._room[1], raw)
        return raw.strip()

    # ---- rows the page script read ----

    def shape_rows(self, rows, day):
        """The film rows for one date as films with dated showings and a link to the film's page."""
        films = []
        prefix = str(self.rec.get("label_prefix", "")).lower()
        # without its label in the record a line that has no label would pass for this one
        has_genre, has_runtime = (self.rec.get(name) for name in ("genre_label", "runtime_label"))
        for row in rows:
            native = (row.get("spanish") or "").strip()
            other = (row.get("english") or "").strip()
            page = self._film_path.fullmatch(str(row.get("path") or ""))
            link = self.prefix + page.group(1) if page and self.prefix else ""
            shows = []
            for show in row.get("shows", []):
                parts = [p.strip() for p in str(show.get("label") or "").split(",")]
                formats = parts[1:] if parts and prefix and parts[0].lower().startswith(prefix) \
                    else parts
                shows.append({"start": self.chip_start(day, show.get("time") or ""),
                              "room": show.get("room") or "", "formats": formats, "url": link})
            films.append({"poster_src": row.get("poster_src") or "",
                          "film": page.group(1) if page else "", "title": other or native,
                          "translated": native, "rating": row.get("rating") or "",
                          "runtime": (has_runtime and row.get("runtime")) or "",
                          "synopsis": row.get("synopsis") or "",
                          "genre": (has_genre and row.get("genre")) or "", "shows": shows})
        return films

    @staticmethod
    def right_day(data, key):
        """True when the page's own selected date is the one asked for."""
        return data.get("day") == key

    def upcoming_with_subtitles(self, raw_films, now_utc, window=(None, None), as_written=False):
        """The films with a showing in the wanted format still to come, earliest film first.

        `window` (from clock_window) keeps the showings that start in it by the cinema's clock,
        both ends included. `as_written` gives the site's own title and words, not the record's.
        """
        word = self.format_word
        genre, rating, room = (str.strip,) * 3 if as_written else (
            self.genre, self.rating, self.room)
        films = []
        for raw in raw_films:
            shows = []
            for show in raw.get("shows", []):
                start = utc(show.get("start", ""))
                if start is None or start <= now_utc or not self._in_window(start, window):
                    continue
                # no word: every showing counts, also one the page gives no format for
                if word and not any(word in str(f).lower() for f in show.get("formats", [])):
                    continue
                url = str(show.get("url") or "")
                shows.append({"start": start.strftime("%Y-%m-%dT%H:%M:%SZ"),
                              "room": room(show.get("room", "")),
                              "url": url if self.prefix and url.startswith(self.prefix) else ""})
            if not shows:
                continue
            shows.sort(key=lambda s: s["start"])
            native = (raw.get("translated") or "").strip()
            title = (raw.get("title") or "").strip()
            title = (native or title) if as_written else (title or native)
            films.append({"title": title, "spanish": native if native.lower() != title.lower() else "",
                          "rating": rating((raw.get("rating") or "").strip()),
                          "runtime": (raw.get("runtime") or "").strip(),
                          "genre": genre(raw.get("genre") or ""),
                          "synopsis": (raw.get("synopsis") or "").strip(),
                          "poster_src": str(raw.get("poster_src") or ""), "shows": shows})
        films.sort(key=lambda f: f["shows"][0]["start"])
        return films

    def _in_window(self, start, window):
        first, last = window
        clock = start.astimezone(self.zone).time().replace(second=0, microsecond=0)
        return (first is None or clock >= first) and (last is None or clock <= last)

    # ---- the showings data the page loads (listened to, never called) ----

    def showtimes_film(self, url):
        """The film code of a showings answer from the saved site itself, else None.

        The site is the same with or without a leading "www.", never on another port. The answer
        must be asked with a "?", also when nothing follows it.
        """
        saved, url = self.rec.get("site_url", ""), str(url)
        host = cinema_record.site_host(saved)
        if not host or cinema_record.site_host(url) != host:
            return None
        try:
            site, got = urlsplit(saved), urlsplit(url)
            if (site.scheme, got.scheme) != ("https", "https") or got.port != site.port:
                return None
        except ValueError:  # a port that is no number
            return None
        match = self._showings_path.match(got.path)
        return match.group(1) if match and "?" in url.partition("#")[0] else None

    def parse_showtimes(self, film, data):
        """One film's showings data as {(film code, UTC start, room in lower case): number}."""
        ids = {}
        sites, times, ident, start_at, room = (
            self.rec.get(k, "") for k in ("data_sites", "data_times", "data_id", "data_start",
                                          "data_room"))
        if not self._code.fullmatch(str(film)) or not isinstance(data, dict) \
                or not isinstance(data.get(sites), list):
            return ids
        for site in data[sites]:
            for showing in site.get(times, []) if isinstance(site, dict) else []:
                if not isinstance(showing, dict):
                    continue
                number = str(showing.get(ident) or "")
                when = utc(showing.get(start_at) or "")
                if when is None or not SHOWING_ID.fullmatch(number):
                    continue
                start = when.astimezone(timezone.utc).strftime(UTC_STAMP)
                ids[(film, start, str(showing.get(room) or "").strip().lower())] = number
        return ids

    def link_showings(self, films, ids):
        """Point each showing at its own seat page when the data named its number."""
        seat = self.rec.get("seat_path", "")
        for film in films:
            code = film.get("film") or ""
            if not self._code.fullmatch(code):
                continue
            for show in film.get("shows", []):
                number = ids.get((code, show.get("start", ""),
                                  str(show.get("room") or "").strip().lower()))
                if number and SHOWING_ID.fullmatch(str(number)) and self.prefix and seat:
                    show["url"] = self.prefix + seat.replace("{film}", code).replace(
                        "{number}", number)

    def poster_id(self, url):
        """The picture's id when the address has exactly the record's shape, else None."""
        match = self._poster.fullmatch(str(url)) if self._poster else None
        return match.group(1) if match else None

    # ---- the list of films to come ----

    def coming_soon_link(self, path):
        """The address of a film's own page from its link on the list; "" for any other link."""
        path = str(path or "")
        if not self._soon_start or not self._soon_path.fullmatch(path):
            return ""
        return self._soon_start + path[len(self._soon_before):]

    def release_date(self, raw):
        """A release date written in the record's words as "2027-03-12", else ""."""
        match = self._release.match(str(raw).lower()) if self._release else None
        if not match:
            return ""
        try:
            return date(int(match.group(3)), self._months[match.group(2)],
                        int(match.group(1))).isoformat()
        except ValueError:  # no such day
            return ""

    def coming_soon_args(self):
        """The record's names for the four scripts of the list, as their one argument."""
        r = self.rec
        return {"start": self._soon_before, "more": r.get("coming_soon_more_word", ""),
                "overlay": r.get("coming_soon_overlay_testid", ""),
                "poster": r.get("poster_attr", ""),
                "genre_row": r.get("film_genre_row_testid", ""),
                "genre_chip": r.get("film_genre_chip_testid", ""),
                "synopsis": r.get("film_synopsis_testid", "")}

    def card_selector(self):
        """The selector of every film on the list (the path is checked by the record)."""
        return f'main article a[href^="{self._soon_before}"]'

    async def count_films(self, page):
        """How many films the list shows now."""
        return await page.evaluate(COUNT_JS, self.coming_soon_args())

    async def press_more(self, page):
        """Press the button for more films; False when there is none, or no word to know it by."""
        args = self.coming_soon_args()
        return bool(args["more"]) and await page.evaluate(MORE_JS, args)

    async def list_films(self, page):
        """The films on the list as it stands."""
        films = await page.evaluate(LIST_JS, self.coming_soon_args())
        return [self._tell_lines(film) for film in films]

    def _tell_lines(self, film):
        """The film with its date and other title picked from the lines of its card.

        The date is the overlay's, else that of a line that begins with the record's release word,
        else that of one above the title. Any other line is never the date: no date is better
        than a wrong one. The other title is the first line after the title that neither
        begins with that word nor repeats the date. With no title no line is above it.
        """
        lines = [(tag, text) for tag, text in film.pop("lines", ()) if text]
        if not lines:
            return film
        title = next((n for n, (tag, _) in enumerate(lines) if tag == "H3"), 0)
        above, below = ([text for tag, text in part if tag != "H3"]
                        for part in (lines[:title], lines[title:]))
        worded = [text for text in above + below
                  if self._release_word and self._release_word.match(text.lower())]
        if not self.release_date(film["release"]):
            film["release"] = next(filter(self.release_date, worded + above), film["release"])
        when = self.release_date(film["release"])
        film["spanish"] = next((text for text in below if text not in worded
                                and not (when and self.release_date(text) == when)), "")
        return film

    async def read_film_page(self, page):
        """A film's own page, once its genres are there: its synopsis, running time and genres."""
        await page.wait_for_selector(f'[data-testid="{self.rec["film_genre_chip_testid"]}"]',
                                     state="attached", timeout=15000)
        return await page.evaluate(DETAIL_JS, self.coming_soon_args())

    # ---- the page script ----

    def page_args(self):
        """The record's page names as the one argument of the page scripts (data, not script)."""
        r = self.rec
        return {"tab": r.get("day_tab_testid", ""), "iso": r.get("day_iso_attr", ""),
                "active": r.get("day_active_attr", ""), "row": r.get("film_row_testid", ""),
                "text": r.get("film_text_testid", ""), "poster": r.get("poster_attr", ""),
                "chip": r.get("showtime_testid", ""), "loading": r.get("loading_word", ""),
                "genre": str(r.get("genre_label", "")).lower(),
                "runtime": str(r.get("runtime_label", "")).lower(),
                "dismiss": r.get("popup_dismiss_testid", "")}

    def check_page_parts(self, parts=NEEDED):
        """Raise RecordError when the record leaves out a part the page cannot be read without."""
        for name in parts:
            if not self.rec.get(name):
                raise cinema_record.RecordError(f"it does not say what {name} is")

    def tab_selector(self):
        """The selector of every date tab on the page (names are checked by the record)."""
        return f'[data-testid="{self.rec["day_tab_testid"]}"][{self.rec["day_iso_attr"]}]'

    def dismiss_selector(self):
        """The selector of the button that closes the page's first question; "" without one."""
        name = self.rec.get("popup_dismiss_testid")
        return f'[data-testid="{name}"]' if name else ""

    async def day_keys(self, page, limit):
        """The date keys the page offers, each real one once, at most `limit`."""
        keys = await page.eval_on_selector_all(
            self.tab_selector(), "(els, a) => els.map(e => e.getAttribute(a))",
            self.rec["day_iso_attr"])
        return list(dict.fromkeys(k for k in keys if k and DATE_KEY.fullmatch(k)))[:limit]

    async def select_day(self, page, key):
        """Choose one date's tab and wait until the page shows it."""
        if not DATE_KEY.fullmatch(str(key)):
            raise ValueError("not a date")
        args = dict(self.page_args(), key=key)
        tab = page.locator(f'{self.tab_selector()[:-len("[" + self.rec["day_iso_attr"] + "]")]}'
                           f'[{self.rec["day_iso_attr"]}="{key}"]').first
        if await tab.get_attribute(self.rec["day_active_attr"], timeout=5000) != "true":
            await tab.evaluate("e => e.click()")  # a script click: the strip may scroll sideways
        await page.wait_for_function(SELECTED_JS, arg=args, timeout=10000)

    async def read_day(self, page, key, settle_ms=500, tries=20):
        """The films on the selected date, taken when the page is ready, on that date and steady."""
        await page.wait_for_timeout(settle_ms)
        previous, films = None, []
        for _ in range(tries):
            data = await page.evaluate(EXTRACT_JS, self.page_args())
            films = self.shape_rows(data.get("rows", []), data.get("day", ""))
            current = json.dumps(films, sort_keys=True)
            loading = any(not s.get("start") for f in films for s in f.get("shows", []))
            ready = (not films and not data.get("loading")) or (bool(films) and not loading)
            starts = [utc(s.get("start", "")) for f in films for s in f.get("shows", [])]
            starts = [s for s in starts if s]
            day = datetime.strptime(key, "%Y-%m-%d").date()
            on_date = not starts or any(self.local_date(s) == day for s in starts)
            if ready and current == previous and self.right_day(data, key) and on_date:
                return films
            previous = current
            await page.wait_for_timeout(settle_ms)
        log.warning("Cinema: the list for %s never settled; using the last read", key)
        return films

