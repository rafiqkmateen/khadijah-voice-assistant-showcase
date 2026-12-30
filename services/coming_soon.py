"""Films coming soon: the cinema's own list of films to come (settings.COMING_SOON_URL), filtered
to the chosen genres, read from the real page in the shared debug Chrome the way a visitor sees it
(Guide 13.9).

Which part of the page means what is not written here: services/cinema_engine.py reads it, as a
city record says, and services/cinema.py makes that reader for this list's own address. A record
that cannot be used is a plain note on the card, before Chrome is asked for.

The page is read like services/cinema.py reads the showings: a new tab in the debug Chrome on the
list, its button for more films pressed until every film card shows, then one visit to each film's
own page for its synopsis, running time and genres. A film is kept only when its own page names one
of the chosen genres (the site's own genre filter is not used). Nothing here signs in, the cookie
banner is never accepted and the cinema's API is never called. The tabs opened here are closed
again and Chrome itself is never touched. The site keeps its order (by release date), so nothing is
sorted.
"""

import asyncio
import contextlib
import json
import logging
import time

from playwright import async_api

import appstate
from services import chrome_debug, cinema_engine, robot_check
import settings
from services.cinema import (
    EMPTY_NOTE,
    ROBOT_NOTE,
    EmptyPage,
    RobotCheck,
    add_english_synopses,
    add_english_titles,
    attach_posters,
    build_reader,
    choice_for,
    debug_chrome_tab,
    dismiss_city_prompt,
    kept_for,
    leave_untranslated,
    plain_text,
    reader_or_note,
    told_of,
    wait_for_selector_or_robot_check,
)

log = logging.getLogger("assistant.comingsoon")

MORE_PRESSES_MAX = 6  # presses of the button for more films before giving up (a dozen cards each)


# ===== Pure helpers (checked in the sandbox against recorded page data) =====


def _wanted(genres):
    """True when one of a film page's genres is among the chosen ones, ignoring case and accents; always, when no genre
    is chosen (COMING_SOON_GENRES empty)."""
    chosen = {plain_text(g) for g in settings.COMING_SOON_GENRES}
    return not chosen or any(plain_text(g) in chosen for g in genres)


def shape_films(raw_films, details, reader=None, as_written=False):
    """The list read joined with each film's own page (by path), in the site's own order, in the shape the card draws.
    Entries with no title or a path that is not a film's own page are dropped, and so is a film whose own page names none of
    the chosen genres (or could not be read): better no film than an unfiltered one. With no
    `reader` handed over, the one for the saved list is made. `as_written` gives the site's own
    title, rating and genres, not the record's words for them."""
    reader = reader or build_reader(page=settings.COMING_SOON_URL)
    rating, genre = (str, str) if as_written else (reader.rating, reader.genre)
    films = []
    seen = set()
    for raw in raw_films:
        path = str(raw.get("path") or "")
        link = reader.coming_soon_link(path)
        title, spanish = ((raw.get(name) or "").strip() for name in ("title", "spanish"))
        title = (spanish or title) if as_written else (title or spanish)
        if not title or not link or path in seen:
            continue
        seen.add(path)
        extra = details.get(path) or {}
        genres = extra.get("genres") or []
        if not _wanted(genres):
            continue
        films.append(
            {
                "poster_src": str(
                    raw.get("poster_src") or ""
                ),  # attach_posters trades it for `poster`, the served address
                "title": title,
                "spanish": spanish if spanish.lower() != title.lower() else "",
                "rating": rating((raw.get("rating") or "").strip()),
                "release": reader.release_date(raw.get("release") or ""),
                "release_text": (raw.get("release") or "").strip(),
                "runtime": (extra.get("runtime") or raw.get("runtime") or "").strip(),
                "genre": genre(", ".join(genres)),
                "synopsis": (extra.get("synopsis") or "").strip(),
                "url": link,
            }
        )
    return films


# ===== Reading the page =====


async def _read_list(page, reader):
    """The list as it stands once two reads in a row agree (each press draws more cards)."""
    await page.wait_for_timeout(settings.CINEMA_SETTLE_MS)
    previous = None
    films = []
    for _ in range(settings.CINEMA_SETTLE_TRIES):
        films = await reader.list_films(page)
        current = json.dumps(films, sort_keys=True)
        if films and current == previous:
            return films
        previous = current
        await page.wait_for_timeout(settings.CINEMA_SETTLE_MS)
    log.warning("Cinema coming soon: the list never settled; using the last read")
    return films


async def _show_every_film(page, reader):
    """Waits for the first cards, then presses the button for more films until it is gone or no
    more cards come. A script click throughout: the cookie banner may cover the button, and the
    banner is never accepted."""
    await wait_for_selector_or_robot_check(
        page, reader.card_selector(), state="attached", timeout=30000
    )
    await page.wait_for_timeout(settings.CINEMA_SETTLE_MS)
    for _ in range(MORE_PRESSES_MAX):
        before = await reader.count_films(page)
        if not await reader.press_more(page):
            return
        for _ in range(settings.CINEMA_SETTLE_TRIES):
            await page.wait_for_timeout(settings.CINEMA_SETTLE_MS)
            if await reader.count_films(page) > before:
                break
        else:
            raise RuntimeError("the list did not grow after its button for more was pressed")
    raise RuntimeError("the list kept growing past the limit")


async def _read_film(context, gate, reader, path):
    """One film's own page: synopsis, running time and genres. A page that fails gives {}, and the film still shows."""
    async with gate:
        page = await context.new_page()
        try:
            await page.goto(
                reader.coming_soon_link(path), wait_until="domcontentloaded", timeout=30000
            )
            return await reader.read_film_page(page)
        except async_api.Error as exc:
            log.warning(
                "Cinema coming soon: %s could not be read (%s)", path, type(exc).__name__
            )
            return {}
        finally:
            with contextlib.suppress(async_api.Error):
                await page.close()


async def _scan(reader, translate=True):
    """One read of the list and of each film's page. `translate` False keeps the site's words."""
    with chrome_debug.in_use():  # Chrome is not closed for being idle while this read runs
        status = await asyncio.to_thread(chrome_debug.ensure_running)
        if status not in ("running", "started"):
            return {
                "ok": False,
                "note": chrome_debug.why_not(status),
            }
        async with debug_chrome_tab() as (context, page):
            await page.goto(settings.COMING_SOON_URL, wait_until="domcontentloaded", timeout=30000)
            await dismiss_city_prompt(page, reader)
            await _show_every_film(page, reader)
            raw = await _read_list(page, reader)
            paths = [r.get("path") for r in raw if reader.coming_soon_link(r.get("path"))]
            gate = asyncio.Semaphore(settings.COMING_SOON_PAGES_AT_ONCE)
            pages = await asyncio.gather(*(_read_film(context, gate, reader, p) for p in paths))
            films = shape_films(raw, dict(zip(paths, pages)), reader, as_written=not translate)
            # Poster pictures, downloaded from inside the still-open list page exactly as In Theaters does from its own
            # page (services/cinema.py attach_posters); a film whose picture cannot be had just shows without one.
            posters = await attach_posters(page, films, reader)
            return {"ok": True, "films": films, "_posters": posters}


async def _scan_with_retry(reader, **given):
    """One read, and if it fails once, one more after a short pause (the site sometimes gives a fresh browser a blank first
    page). A second failure goes up to the caller. A read that timed out is not repeated.
    `given`: _scan's."""
    try:
        return await _scan(reader, **given)
    except (RobotCheck, EmptyPage):
        raise  # neither is a blank first page: a second read would only meet it again
    except (async_api.Error, OSError, ValueError, RuntimeError) as exc:
        log.warning(
            "Cinema coming soon: first read failed (%s: %s); trying once more",
            type(exc).__name__,
            str(exc)[:120],
        )
    await asyncio.sleep(settings.COMING_SOON_RETRY_PAUSE_SECONDS)
    return await _scan(reader, **given)


async def get_coming_soon():
    """What /graph/coming-soon answers. Cached; one read at a time; never raises. A plain note, and
    no read, when no list is set up or its city record cannot be used: that is looked at first, so
    a kept list is not shown past it. Of the choices saved about films only the one about
    translating is this card's; a kept list serves only the choice and the record it was read for.
    """
    reader, answer = reader_or_note(
        settings.COMING_SOON_URL,
        "No coming-soon page is set up.",
        cinema_engine.COMING_SOON_NEEDED,
    )
    if answer:
        return answer
    # the settings page has this choice on or greyed by the cinema's page, not by this list's; a
    # saved "off" holds either way, so that decides only whether an odd value is told of
    choice = choice_for(reader, names=("translate",), by_cinema=True)
    told, asked = told_of(choice), kept_for(choice)
    state = appstate.coming_soon
    now = time.time()
    if state.data and now < state.expires and state.asked_for == asked:
        return {**state.data, **told, "cached": True, "read_at": state.t}
    if state.running:
        return {"ok": False, "note": "A check is already running."}
    if now - state.last_run < settings.CINEMA_MIN_INTERVAL_SECONDS:
        return {"ok": False, "note": "Please wait a moment before checking again."}
    state.running = True
    state.last_run = now
    given = {} if choice.translate else {"translate": False}
    try:
        result = await robot_check.run_with_budget(
            _scan_with_retry(reader, **given), settings.COMING_SOON_TIMEOUT_SECONDS
        )
    except asyncio.TimeoutError:
        log.warning(
            "Cinema coming soon read timed out after %s s",
            settings.COMING_SOON_TIMEOUT_SECONDS,
        )
        return {"ok": False, "note": f"The {settings.cinema_chain()} page took too long to read."}
    except RobotCheck:
        log.warning("Cinema coming soon read stopped: the site is showing its robot check")
        return {"ok": False, "note": ROBOT_NOTE}
    except EmptyPage:
        log.warning("Cinema coming soon read stopped: the page came back empty")
        return {"ok": False, "note": EMPTY_NOTE}
    except (
        async_api.Error,
        OSError,
        ValueError,
        RuntimeError,
    ) as exc:  # the card gets a plain note, the log the cause
        log.warning(
            "Cinema coming soon read failed: %s: %s", type(exc).__name__, str(exc)[:200]
        )
        return {"ok": False, "note": f"Could not read the {settings.cinema_chain()} page."}
    finally:
        state.running = False
    if not result.get("ok"):
        return result
    posters = result.pop(
        "_posters", {}
    )  # the pictures stay on the server; the card gets only their addresses
    complete = True
    if choice.translate:
        complete, _ = await asyncio.gather(
            add_english_synopses(result["films"]), add_english_titles(result["films"], reader)
        )
    else:
        leave_untranslated(result["films"])
    state.t = time.time()
    state.expires = state.t + settings.COMING_SOON_CACHE_SECONDS
    if not complete:  # a failed translation is retried soon, not after the hour
        state.expires = min(state.expires, state.t + settings.CINEMA_RETRY_SECONDS)
    state.data, state.asked_for = result, asked
    state.posters = (
        posters  # replaced whole, like In Theaters: the pictures held match the films shown
    )
    return {**result, **told, "cached": False, "read_at": state.t}
