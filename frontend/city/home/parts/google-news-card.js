// The Google News card, laid out like Google News's own dark pages inside the card: a tab row (Home, For you, Following), the
// category row (U.S., World, ... Health), and the stories as story groups: the headline on top, its source and time under it, three
// related headlines side by side under that (stacked in a narrow card), and a "See more headlines & perspectives" link.
// Following is a page of tiles (Topics & sources, Saved searches, Saved stories).
//
// Built with this project's own code and names. All the news comes from the server (routes/news.py), which reads only Google's
// public RSS feeds; nothing is read from Google's pages. Every link opens the publisher (or Google News) in a new tab, never the
// dashboard. "For you" is the newest stories of the topics in the owner's followed file and says so ("From your topics"); it is not
// Google's own pick for him. There are no pictures (the owner's decision): a source shows as its small lettered mark and its name, which
// needs no network. Everything from the server is written with textContent, never as HTML.
// Loads before cards.js, whose NODE_OPEN table names openGoogleNews.

const GN_HOME = 'home';
const GN_FOR_YOU = 'foryou';
const GN_FOLLOWING = 'following';
// Google's fixed sections, built in so the category row never depends on a request (the server checks the same ids in routes/news.py
// NEWS_CATEGORIES before it asks Google).
const GN_CATEGORIES = [
    { name: 'U.S.', id: 'CAAqIggKIhxDQkFTRHdvSkwyMHZNRGxqTjNjd0VnSmxiaWdBUAE' },
    { name: 'World', id: 'CAAqJggKIiBDQkFTRWdvSUwyMHZNRGx1YlY4U0FtVnVHZ0pWVXlnQVAB' },
    { name: 'Local', id: 'CAAqHAgKIhZDQklTQ2pvSWJHOWpZV3hmZGpJb0FBUAE' },
    { name: 'Business', id: 'CAAqJggKIiBDQkFTRWdvSUwyMHZNRGx6TVdZU0FtVnVHZ0pWVXlnQVAB' },
    { name: 'Technology', id: 'CAAqJggKIiBDQkFTRWdvSUwyMHZNRGRqTVhZU0FtVnVHZ0pWVXlnQVAB' },
    { name: 'Entertainment', id: 'CAAqJggKIiBDQkFTRWdvSUwyMHZNREpxYW5RU0FtVnVHZ0pWVXlnQVAB' },
    { name: 'Sports', id: 'CAAqJggKIiBDQkFTRWdvSUwyMHZNRFp1ZEdvU0FtVnVHZ0pWVXlnQVAB' },
    { name: 'Science', id: 'CAAqJggKIiBDQkFTRWdvSUwyMHZNRFp0Y1RjU0FtVnVHZ0pWVXlnQVAB' },
    { name: 'Health', id: 'CAAqIQgKIhtDQkFTRGdvSUwyMHZNR3QwTlRFU0FtVnVLQUFQAQ' }
];
const GN_TOP_TABS = [
    { id: GN_HOME, label: 'Home' },
    { id: GN_FOR_YOU, label: 'For you' },
    { id: GN_FOLLOWING, label: 'Following' }
];
const GN_FOLLOW_TABS = [
    { id: 'topics', label: 'Topics & sources' },
    { id: 'searches', label: 'Saved searches' },
    { id: 'stories', label: 'Saved stories' }
];
const GN_RELATED_SHOWN = 3; // related headlines beside each lead story, as on Google's page
const GN_TIMEOUT_MS = 20000; // the server time-boxes Google itself; this only stops a request that never answers

let gnCard = null; // the open card's parts and state; replaced each time the card opens

// The address the "Open Google News" button opens, under the Google account from config.json ("google_news_authuser", sent in
// the server's hello message; empty = Google's default account).
function googleNewsUrl() {
    const who = appConfig.googleNewsAuthuser;
    return 'https://news.google.com/' + (who ? '?authuser=' + encodeURIComponent(who) : '');
}

// ---- small pieces ----

// A link that leaves the dashboard: always a new tab, never able to reach back into this page.
function gnLink(cls, text, url) {
    const a = el('a', cls, text);
    a.href = url;
    a.target = '_blank';
    a.rel = 'noopener noreferrer';
    return a;
}

// "Just now", "4 minutes ago", "4 hours ago", "Yesterday", "3 days ago", then the date.
function gnAgo(iso, now = Date.now()) {
    const t = Date.parse(iso || '');
    if (isNaN(t)) return '';
    const min = Math.round((now - t) / 60000);
    if (min < 1) return 'Just now';
    if (min < 60) return min === 1 ? '1 minute ago' : `${min} minutes ago`;
    const h = Math.floor(min / 60);
    if (h < 24) return h === 1 ? '1 hour ago' : `${h} hours ago`;
    const d = Math.floor(h / 24);
    if (d === 1) return 'Yesterday';
    if (d < 7) return `${d} days ago`;
    return new Date(t).toLocaleDateString('en-US', { month: 'short', day: 'numeric' });
}

// A source's mark: its first letter in a circle, the circle's shade worked out from the name (the same source always gets the same).
function gnHue(name) {
    let h = 0;
    for (const ch of String(name || '')) h = (h * 31 + ch.codePointAt(0)) % 360;
    return h;
}
function gnMark(name, cls = 'gn-mark') {
    const m = el(
        'span',
        cls,
        (
            String(name || '?')
                .trim()
                .charAt(0) || '?'
        ).toUpperCase()
    );
    m.style.setProperty('--gn-hue', String(gnHue(name)));
    m.setAttribute('aria-hidden', 'true');
    return m;
}
function gnSource(name) {
    const s = el('div', 'gn-src');
    s.append(gnMark(name), el('span', 'gn-src-name', name || 'Unknown source'));
    return s;
}

// One story group, as Google draws it.
function gnStory(g) {
    const card = el('article', 'gn-story');
    if (g.topic) card.append(el('div', 'gn-topic', g.topic)); // "From your topics": which followed topic it came from
    card.append(gnLink('gn-head', g.title, g.url));
    const lead = el('div', 'gn-lead');
    lead.append(gnSource(g.source));
    const when = gnAgo(g.at);
    if (when) lead.append(el('span', 'gn-time', when));
    card.append(lead);
    const related = (g.related || []).slice(0, GN_RELATED_SHOWN);
    if (related.length) {
        const ul = el('ul', 'gn-related');
        related.forEach(r => {
            const li = el('li', 'gn-rel');
            li.append(gnSource(r.source), gnLink('gn-rel-title', r.title, r.url));
            const t = gnAgo(r.at);
            if (t) li.append(el('div', 'gn-meta', t));
            ul.append(li);
        });
        card.append(ul);
    }
    if (g.more) card.append(gnLink('gn-more', 'See more headlines & perspectives', g.more));
    return card;
}

// The server's answer as story groups. An older server sent only a flat headline list ("items"): each becomes a group of one.
function gnGroups(d) {
    if (d && Array.isArray(d.groups) && d.groups.length) return d.groups;
    if (d && Array.isArray(d.items) && d.items.length)
        return d.items.map(i => ({ title: i.title, url: i.url, source: i.source, at: i.when }));
    return [];
}

// ---- the card's tabs ----

function gnTab(label, selected, onClick) {
    const b = el('button', 'gn-tab', label);
    b.type = 'button';
    b.setAttribute('role', 'tab');
    b.setAttribute('aria-selected', String(!!selected));
    b.addEventListener('click', onClick);
    return b;
}

function gnDrawTabs() {
    const c = gnCard;
    c.tabs.replaceChildren(...GN_TOP_TABS.map(t => gnTab(t.label, c.view === t.id, () => gnShow(t.id))));
    c.cats.replaceChildren(...GN_CATEGORIES.map(cat => gnTab(cat.name, c.view === 'cat:' + cat.id, () => gnShow('cat:' + cat.id))));
}

// A fresh request for the body: anything older that answers later is dropped, as is anything for a card that has closed.
function gnBegin(view) {
    const c = gnCard;
    c.view = view;
    const seq = ++c.seq;
    gnDrawTabs();
    c.body.replaceChildren(el('div', 'card-dim gn-note', 'Gathering headlines...'));
    return () => gnCard === c && c.tk === cardToken && c.seq === seq;
}

function gnNote(text) {
    gnCard.body.replaceChildren(el('div', 'card-dim gn-note', text));
}

async function gnStories(url, current, heading, emptyText) {
    let d;
    try {
        d = await getJSON(url, { timeoutMs: GN_TIMEOUT_MS });
    } catch (e) {
        if (current()) gnNote('Could not load headlines.');
        return;
    }
    if (!current()) return;
    const groups = gnGroups(d);
    if (!groups.length) return gnNote((d && d.reason) || emptyText || 'No headlines right now.');
    const nodes = [];
    if (heading) nodes.push(heading);
    groups.forEach(g => nodes.push(gnStory(g)));
    gnCard.body.replaceChildren(...nodes);
}

// A heading row over a list: a back link to Following when the list came from one of its tiles.
function gnHeading(title, back) {
    const h = el('div', 'gn-heading');
    if (back) {
        const b = el('button', 'gn-back', '‹ Following');
        b.type = 'button';
        b.addEventListener('click', () => gnShow(GN_FOLLOWING));
        h.append(b);
    }
    h.append(el('h3', 'gn-heading-title', title));
    return h;
}

function gnShow(view) {
    if (!gnCard) return;
    const current = gnBegin(view);
    if (view === GN_HOME) return gnStories('/news/google', current, gnHeading('Top stories'), 'No headlines right now.');
    if (view === GN_FOR_YOU)
        return gnStories('/news/google/foryou', current, gnHeading('From your topics'), 'No stories from your topics right now.');
    if (view === GN_FOLLOWING) return gnFollowing(current);
    if (view.startsWith('cat:')) {
        const id = view.slice(4);
        const cat = GN_CATEGORIES.find(x => x.id === id);
        return gnStories('/news/google/topic/' + encodeURIComponent(id), current, gnHeading(cat ? cat.name : 'Stories'));
    }
}

// A tile on the Following page opens its stories in the card.
function gnOpenTile(kind, item) {
    if (!gnCard) return;
    const current = gnBegin(GN_FOLLOWING);
    const heading = gnHeading(kind === 'search' ? `“${item}”` : item.name, true);
    if (kind === 'topic') return gnStories('/news/google/topic/' + encodeURIComponent(item.id), current, heading);
    if (kind === 'source')
        return gnStories(
            '/news/google/search?site=' + encodeURIComponent(item.site),
            current,
            heading,
            'No stories from this source right now.'
        );
    return gnStories('/news/google/search?q=' + encodeURIComponent(item), current, heading);
}

// ---- Following: the tiles page ----

function gnTile(name, onClick) {
    const t = el('button', 'gn-ftile');
    t.type = 'button';
    t.append(gnMark(name, 'gn-ftile-mark'), el('span', 'gn-ftile-name', name), el('span', 'gn-ftile-arrow', '›'));
    t.setAttribute('aria-label', name);
    t.addEventListener('click', onClick);
    return t;
}

function gnTileGroup(title, tiles) {
    const sec = el('section', 'gn-fgroup');
    sec.append(el('h4', 'gn-fgroup-h', title));
    if (!tiles.length) sec.append(el('div', 'card-dim gn-note', 'Nothing here yet.'));
    else {
        const grid = el('div', 'gn-ftiles');
        grid.append(...tiles);
        sec.append(grid);
    }
    return sec;
}

function gnFollowingPage() {
    const c = gnCard;
    const f = c.follow || { topics: [], local: [], sources: [], searches: [] };
    const sub = el('div', 'gn-subtabs');
    sub.setAttribute('role', 'tablist');
    sub.setAttribute('aria-label', 'Following');
    sub.append(
        ...GN_FOLLOW_TABS.map(t =>
            gnTab(t.label, c.followTab === t.id, () => {
                c.followTab = t.id;
                gnFollowingPage();
            })
        )
    );
    const page = [sub];
    if (c.followTab === 'topics') {
        page.push(
            gnTileGroup(
                'Topics',
                f.topics.map(t => gnTile(t.name, () => gnOpenTile('topic', t)))
            ),
            gnTileGroup(
                'Local',
                f.local.map(t => gnTile(t.name, () => gnOpenTile('topic', t)))
            ),
            gnTileGroup(
                'Sources',
                f.sources.map(s => gnTile(s.name, () => gnOpenTile('source', s)))
            )
        );
    } else if (c.followTab === 'searches') {
        page.push(
            gnTileGroup(
                'Saved searches',
                f.searches.map(q => gnTile(q, () => gnOpenTile('search', q)))
            )
        );
    } else {
        page.push(el('div', 'card-dim gn-note', 'Saved stories stay in your Google account. Open Google News to read them.'));
    }
    c.body.replaceChildren(...page);
}

async function gnFollowing(current) {
    if (!gnCard.follow) await gnLoadFollow();
    if (!current()) return;
    if (!gnCard.follow) return gnNote('Could not load the followed list.');
    gnFollowingPage();
}

// The followed file (asked once when the card opens, again from Following if that failed; the server reads the file fresh each time).
async function gnLoadFollow() {
    const c = gnCard;
    try {
        const d = await getJSON('/news/google/following', { timeoutMs: GN_TIMEOUT_MS });
        if (gnCard !== c || !d || !d.ok) return;
        c.follow = {
            topics: d.topics || [],
            local: d.local || [],
            sources: d.sources || [],
            searches: d.searches || []
        };
    } catch (e) {
        /* Following says so when it is opened; every other tab works without it */
    }
}

// ---- opening the card ----

function openGoogleNews() {
    const tk = openPanel('Google News', 'Gathering headlines...', 'google-news', { wide: true });
    const root = el('div', 'gn');
    const col = el('div', 'gn-col');
    const tabs = el('nav', 'gn-tabs');
    tabs.setAttribute('role', 'tablist');
    tabs.setAttribute('aria-label', 'Google News');
    const cats = el('nav', 'gn-cats');
    cats.setAttribute('role', 'tablist');
    cats.setAttribute('aria-label', 'Categories');
    const body = el('div', 'gn-body');
    body.dataset.asWritten = ''; // headlines: not renamed
    const foot = el('div', 'gn-foot');
    foot.append(cardButton('Open Google News', () => window.open(googleNewsUrl(), '_blank', 'noopener')));
    col.append(tabs, cats, body, foot);
    root.append(col);
    gnCard = { tk, root, tabs, cats, body, view: GN_HOME, followTab: 'topics', follow: null, seq: 0 };
    showCard(tk, root);
    gnLoadFollow();
    gnShow(GN_HOME);
}
