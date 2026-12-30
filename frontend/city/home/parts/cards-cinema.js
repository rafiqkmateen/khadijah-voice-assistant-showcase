// ===== In Theaters and Coming Soon (the cinema chain's site: a wide card at its node) =====

// The server (services/cinema.py) reads the cinema's page and answers with the showings still to come on the first date that
// has any, of the kind and between the times chosen on the settings page. What the answer says about those choices is drawn;
// where it says nothing, the page's own settings hold. A time links only to the chain's own pages (the same prefix as
// settings.CINEMA_ORDER_URL_PREFIX).
const cinemaOrderPrefix = () => cinemaSite('order_url_prefix');
// Military time, four digits with no colon: 1840, midnight 0000; on the 12-hour clock chosen at setup 6:40 PM. By the time zone
// that came with the answer `d`, else the saved one (the computer's own when none is saved).
const cinemaClock = (iso, d) => { const twelve = (globalThis.CITY_TEMPLATE || globalThis.CITY_SETUP || {}).hour24 === false; const said = new Date(iso).toLocaleTimeString(twelve ? 'en-US' : 'en-GB', { hour: twelve ? 'numeric' : '2-digit', minute: '2-digit', hourCycle: twelve ? 'h12' : 'h23', timeZone: pageTimeZone(), ...(d && d.timezone ? { timeZone: d.timezone } : {}) }); return twelve ? said.replace(/\s/g, ' ') : said.replace(':', ''); };
function cinemaDay(d) {
    if (d.when === 'today') return 'Today';
    if (d.when === 'tomorrow') return 'Tomorrow';
    return new Date(d.date + 'T12:00:00Z').toLocaleDateString('en-US', {
        weekday: 'long',
        month: 'short',
        day: 'numeric',
        timeZone: 'UTC'
    });
}

// What both cinema cards show for a film before its showings or release date: the title (the caller's element, a plain span or
// a button), rating/runtime/genre, and the title in the other language (the page's Spanish title, or for a Spanish-only title its
// English translation; none when the films are not translated).
function filmBox(f, title) {
    const box = el('section', 'cine-film');
    const head = el('div', 'cine-head');
    head.append(title);
    const meta = [f.rating, f.runtime, f.genre].filter(Boolean).join(' · ');
    if (meta) head.append(el('span', 'cine-meta', meta));
    box.append(head);
    const other = f.spanish || f.english;
    if (other) box.append(el('div', 'cine-es', other));
    return box;
}

// The poster at the front of a film's box, when the server downloaded one: a picture from this server's own address, dropped
// again if it will not load.
function filmPoster(f, box) {
    if (f.poster && f.poster.startsWith('/graph/poster/')) {
        const pic = el('img', 'cine-poster');
        pic.alt = '';
        pic.src = f.poster;
        pic.addEventListener('error', () => {
            pic.remove();
            box.classList.remove('cine-with-poster');
        });
        box.classList.add('cine-with-poster');
        box.prepend(pic);
    }
}

// The synopsis in English, or the site's own words: as they are when the answer `d` says that the films are not translated,
// else with a word that the translation was not available. Null when the film has none.
function filmSynopsis(f, d) {
    const text = f.synopsis || f.synopsis_es;
    const asked = !(d && d.translated === false);
    return text ? el('div', 'cine-syn', f.synopsis || !asked ? text : text + ' (Spanish: no translation available)') : null;
}

// The times chosen, as the two texts about no showings say them: ' from 1830 to 2100', one end alone, or nothing.
function cinemaTimes(d) {
    if (!Array.isArray(d.window)) return '';
    // "18:30" in the look of the showings: read and written in one zone, so the hour stays
    const [from, to] = d.window.map(time => (time ? cinemaClock('2026-01-01T' + time + ':00Z', { timezone: 'UTC' }) : ''));
    if (!from) return to ? ' until ' + to : '';
    return ' from ' + from + (to ? ' to ' + to : '');
}

// A line for each saved choice that could not be used, in the server's own sentences; what is not a text is left out.
function cinemaNotes(d) {
    return (Array.isArray(d.notes) ? d.notes : []).filter(note => note && typeof note === 'string').map(note => el('div', 'cine-note', note));
}

// The last line of both cards: how long ago the cinema's page was read.
function cinemaReadFrom(d) {
    const mins = Math.max(0, Math.round((Date.now() / 1000 - d.read_at) / 60));
    return el('div', 'cine-foot card-dim', 'Read from the ' + cinemaChain() + ' page ' + (mins < 1 ? 'just now' : mins + ' min ago'));
}

// The note of both cards when no answer could be had from the server.
function cinemaFault(e) {
    if (e instanceof ApiError && e.status === 404) return 'The server does not know this node yet. It needs the latest server update.';
    if (e instanceof ApiError && e.status) return 'The server returned HTTP ' + e.status + '.';
    return 'Could not reach the server.';
}

function cinemaFilm(f, d) {
    const box = filmBox(f, el('span', 'cine-title', f.title));
    filmPoster(f, box);
    // The synopsis sits under every film, always shown.
    const syn = filmSynopsis(f, d);
    if (syn) box.append(syn);
    const times = el('div', 'cine-times');
    f.shows.forEach(s => {
        // A time with an address is a link to that showing's seat page on the cinema's own site (or, when the number was not
        // known, to its film's page), opened in a new tab: signing in and paying happen there, never here.
        const linked = !!cinemaOrderPrefix() && !!s.url && s.url.startsWith(cinemaOrderPrefix());
        const chip = el(linked ? 'a' : 'span', 'cine-time');
        if (linked) {
            chip.href = s.url;
            chip.target = '_blank';
            chip.rel = 'noopener noreferrer';
            chip.title = s.url.includes('/funciones/')
                ? 'Choose seats on the ' + cinemaChain() + ' site'
                : 'Open this film on the ' + cinemaChain() + ' site';
        }
        chip.append(el('b', '', cinemaClock(s.start, d)), el('i', '', s.room));
        times.append(chip);
    });
    box.append(times);
    return box;
}

function cinemaView(d) {
    const wrap = el('div', 'cine-wrap');
    if (!d.ok || !Array.isArray(d.films)) { // a reply with no film list is a plain note, never a script error
        wrap.append(el('div', 'card-dim', d.note || 'No showings available.'));
        return wrap;
    }
    wrap.append(...cinemaNotes(d));
    // The kind of showing: a label that came with the answer is written as sent, and an empty one means every showing. Without
    // one it is the page's own, which stands in small letters inside a sentence.
    const sent = typeof d.format_label === 'string';
    const label = sent ? d.format_label : cinemaLabel();
    const none = 'No ' + (label ? (sent ? label : label.toLowerCase()) + ' ' : '') + 'showings' + cinemaTimes(d);
    if (!d.films.length) {
        wrap.append(el('div', 'card-dim', none + ' in the next ' + d.checked + ' days.'));
    } else {
        wrap.append(el('div', 'cine-day', (label ? label + ' · ' : '') + cinemaDay(d)));
        if (d.when !== 'today') {
            wrap.append(el('div', 'card-dim', none + ' are left today, so this is the next day that has some.'));
        }
        d.films.forEach(f => wrap.append(cinemaFilm(f, d)));
    }
    wrap.append(cinemaReadFrom(d));
    return wrap;
}

let cinemaRequest = null; // one page read at a time: a second click while it runs waits for the same answer
async function openCinema() {
    const tk = openPanel(
        cinemaTitle(),
        'Reading the ' + cinemaChain() + ' page... this can take up to half a minute.',
        'in-theaters',
        {
            wide: true,
            closeMs: CINEMA_CARD_MS
        }
    );
    // Both cards ask with api(), not getJSON(): a server error that carries JSON must come to cinemaFault, not pass for an answer.
    if (!cinemaRequest) cinemaRequest = api('/graph/cinema', { method: 'POST', timeoutMs: 0 }).finally(() => (cinemaRequest = null));
    let view;
    try {
        view = cinemaView(await cinemaRequest);
    } catch (e) {
        view = cinemaView({ ok: false, note: cinemaFault(e) });
    }
    showCard(tk, view); // nothing is written if the card closed, or another opened, while the page was being read
}

// Coming Soon: the films of the cinema site's own Pronto list in the chosen genres, in the site's order (by release date). The
// server (services/coming_soon.py) answers in English, or in the site's own words when the films are not translated; each film's
// title opens its synopsis, and "Film page" opens the film's own page on the cinema's site in a new tab.
const comingSoonPagePrefix = () => cinemaSite('coming_soon_page_prefix'); // the same as settings.COMING_SOON_PAGE_PREFIX
function comingSoonFilm(f, d) {
    const syn = filmSynopsis(f, d);
    const title = syn ? el('button', 'cine-title cine-title-btn', f.title) : el('span', 'cine-title', f.title);
    const box = filmBox(f, title);
    filmPoster(f, box);
    if (syn) {
        syn.hidden = true;
        title.type = 'button';
        title.setAttribute('aria-expanded', 'false');
        title.addEventListener('click', () => {
            syn.hidden = !syn.hidden;
            title.setAttribute('aria-expanded', String(!syn.hidden));
        });
        box.append(syn);
    }
    const when = f.release
        ? new Date(f.release + 'T12:00:00Z').toLocaleDateString('en-US', {
              month: 'short',
              day: 'numeric',
              year: 'numeric',
              timeZone: 'UTC'
          })
        : f.release_text;
    const times = el('div', 'cine-times');
    if (when) times.append(el('span', 'cine-time', 'Opens ' + when));
    if (comingSoonPagePrefix() && f.url && f.url.startsWith(comingSoonPagePrefix())) {
        const link = el('a', 'cine-time', 'Film page');
        link.href = f.url;
        link.target = '_blank';
        link.rel = 'noopener noreferrer';
        link.title = 'Open this film on the ' + cinemaChain() + ' site';
        times.append(link);
    }
    box.append(times);
    return box;
}

function comingSoonView(d) {
    const wrap = el('div', 'cine-wrap');
    if (!d.ok || !Array.isArray(d.films)) { // a reply with no film list is a plain note, never a script error
        wrap.append(el('div', 'card-dim', d.note || 'No films available.'));
        return wrap;
    }
    wrap.append(...cinemaNotes(d));
    if (!d.films.length) {
        wrap.append(el('div', 'card-dim', 'No films coming soon in these genres.'));
    } else {
        wrap.append(el('div', 'cine-day', d.films.length + ' films coming soon · by release date'));
        d.films.forEach(f => wrap.append(comingSoonFilm(f, d)));
    }
    wrap.append(cinemaReadFrom(d));
    return wrap;
}

let comingSoonRequest = null; // one page read at a time: a second click while it runs waits for the same answer
async function openComingSoon() {
    const tk = openPanel(
        comingSoonTitle(),
        'Reading the ' + cinemaChain() + ' page... the first read can take up to two minutes.',
        'coming-soon',
        {
            wide: true,
            closeMs: CINEMA_CARD_MS
        }
    );
    if (!comingSoonRequest) {
        comingSoonRequest = api('/graph/coming-soon', { method: 'POST', timeoutMs: 0 }).finally(() => (comingSoonRequest = null));
    }
    let view;
    try {
        view = comingSoonView(await comingSoonRequest);
    } catch (e) {
        view = comingSoonView({ ok: false, note: cinemaFault(e) });
    }
    showCard(tk, view);
}

