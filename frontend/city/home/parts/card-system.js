// The card machinery: the one card that opens at its node (#card-panel), the Great Debate panel on the right and the timers
// that close both. What each card SHOWS is cards.js (and companion-card.js). Everything from the server is written with
// textContent only, never as HTML.
//
// Every node's answer is the card in the stage beside its group's node list, including the broker reports and the cinema
// (her-cards-dock-place.css places #card-panel; the shell hooks in shell-views.js mark the node). The Great Debate keeps a panel of its own
// next to it (#debate-panel), because it is typed into at length.

const cardPanel = must('card-panel');
const cardBody = must('card-body');
const cardTitle = must('card-title');
let cardToken = 0; // a newer card open (or a close) makes older async renders stop

// ===== Small helpers every card uses =====

const el = (tag, cls, text) => {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text !== undefined) e.textContent = text;
    return e;
};
const fmtWhen = iso => {
    const d = new Date(iso);
    if (isNaN(d)) return '';
    // the package: the clock chosen at setup (window.CITY_TEMPLATE.hour24 false: 12-hour with AM or PM)
    const mm = String(d.getMinutes()).padStart(2, '0');
    const hhmm = (window.CITY_TEMPLATE || window.CITY_SETUP || {}).hour24 === false
        ? ((d.getHours() % 12) || 12) + ':' + mm + (d.getHours() < 12 ? ' AM' : ' PM')
        : String(d.getHours()).padStart(2, '0') + mm; // military time: 1840, midnight 0000
    return `${d.getMonth() + 1}/${d.getDate()} ${hhmm}`;
};
const fmtBytes = b => (b >= 1e9 ? (b / 1e9).toFixed(1) + ' GB' : b >= 1e6 ? Math.round(b / 1e6) + ' MB' : Math.round(b / 1e3) + ' KB');

// A tolerant read on top of core.js's api(): an error status that still carries a JSON body (the server's
// {ok:false, note}) comes back as that body instead of throwing. No timeout unless a caller sets one.
async function getJSON(url, opts) {
    try {
        return await api(url, { timeoutMs: 0, ...opts });
    } catch (e) {
        if (e instanceof ApiError && e.body && typeof e.body === 'object') return e.body;
        throw e;
    }
}

// ===== Helpers that more than one card file uses =====

// A card's title: its node's name (graph-nodes.js; his own from config.json "page_words" "node_labels", separation fix 4).
function nodeTitle(id) {
    const n = typeof NODES !== 'undefined' && NODES[id];
    return (n && n.label) || id;
}

// A heading and a bullet list. An item is usually just a string; one with its own real link (17-OCT-26 local
// news links rework: the news card's sources and activities) is {title, url} instead and renders as a clickable
// headline that opens in a new tab, never the dashboard itself. {title, url: ''} (no link found for that one) and
// a plain string both render as plain text, the same as before.
function bulletSection(box, heading, items) {
    box.append(el('div', 'card-div', heading));
    const ul = el('ul', 'card-bullets');
    items.forEach(t => {
        const li = el('li', '');
        if (t && typeof t === 'object' && t.url) {
            const a = document.createElement('a');
            a.href = t.url;
            a.target = '_blank';
            a.rel = 'noopener noreferrer';
            a.textContent = t.title;
            li.append(a);
        } else {
            li.textContent = t && typeof t === 'object' ? t.title : t;
        }
        ul.append(li);
    });
    box.append(ul);
}

// A thin bar whose fill is `pct` percent wide.
function thinBar(pct) {
    const bar = el('div', 'card-bar thin');
    const fill = el('i');
    fill.style.width = pct + '%';
    bar.append(fill);
    return bar;
}

// ===== Closing by themselves =====

const CARD_MS = 60000; // a card: 1 minute (the owner's number)
const REPORT_CARD_MS = 10 * 60000; // a broker report card: 10 minutes, it is read at length
const CINEMA_CARD_MS = 3 * 60000; // the cinema cards: 3 minutes, like a report
const NETDOCTOR_CARD_MS = 3 * 60000; // the Network Doctor card: 3 minutes, a check takes a while and the card is read
const DEBATE_CARD_MS = 5 * 60000; // the Great Debate panel: 5 minutes, because it is typed into

// ===== The card at the node =====

let cardCloseMs = CARD_MS; // the open card's own inactivity time (autoClose reads it each time it arms)

// The chip in a card's header shows which node the card belongs to. Its image is the node's `logo` in graph-nodes.js.
function addCardLogo(logoId) {
    const old = document.getElementById('card-logo');
    if (old) old.remove();
    const l = logoId ? logoOf(logoId) : null;
    if (!l || !l.files || !l.files.length) return;
    const chip = el('span');
    chip.id = 'card-logo';
    if (l.light) chip.classList.add('light');
    const im = document.createElement('img');
    // No picture file: the chip shows the node's letters (more than 6: the first 3) at 8 px, or as much smaller as a wide word needs:
    // its corners stay 10.75 px or less from the middle, the round edge stands at 11. A capital's foot is 0.414 of its size below the middle.
    im.onerror = () => {
        const word = l.badge || '';
        const letters = el('b', '', word.length > 6 ? word.slice(0, 3) : word);
        const font = px => `700 ${px}px/1 system-ui, sans-serif`;
        const ruler = document.createElement('canvas').getContext('2d'); // measures also while the card is hidden
        ruler.font = font(100);
        const half = ruler.measureText(letters.textContent).width / 200;
        const size = Math.floor(Math.min(8, 10.75 / Math.hypot(half, 0.414)) * 100) / 100;
        letters.style.cssText = `font: ${font(size)}; color: ${l.light ? '#0a1426' : '#eef2f6'};`;
        chip.replaceChildren(letters);
    };
    im.src = l.files[0];
    im.alt = '';
    chip.appendChild(im);
    cardTitle.before(chip);
}

// 'wide' or '' (normal). A wide card holds a report's tables or the cinema list; the stylesheet's #card-panel[data-size='wide'] rule
// sets its width.
function setCardSize(size) {
    cardPanel.dataset.size = size || '';
}

// Opens the card with a loading line and returns its token. Pass the token to showCard()/noteCard() later: they do nothing if a
// newer card has opened since. opts: { wide: true } for a wide card, { closeMs } for its own inactivity time.
function openPanel(title, loading, logoId, opts = {}) {
    addCardLogo(logoId);
    cardTitle.textContent = title;
    cardCloseMs = opts.closeMs || CARD_MS;
    cardPanel.hidden = false;
    if (typeof cardOpened === 'function') cardOpened(logoId); // shell-views.js: mark the node as the open one
    setCardSize(opts.wide ? 'wide' : '');
    cardBody.replaceChildren(el('div', 'card-dim card-loading', loading || 'Loading...')); // card-loading: the only thing autoClose waits on
    cardBody.scrollTop = 0;
    return ++cardToken;
}
const showCard = (token, ...nodes) => {
    if (token === cardToken) cardBody.replaceChildren(...nodes);
};
const noteCard = (token, text) => showCard(token, el('div', 'card-dim', text));
const cardButton = (label, fn) => {
    const b = el('button', 'card-btn', label);
    b.type = 'button';
    b.addEventListener('click', fn);
    return b;
};
const cardRow = (a, b, cls) => {
    const r = el('div', 'card-row' + (cls ? ' ' + cls : ''));
    r.append(el('span', '', a), el('span', '', b));
    return r;
};
function closeCard() {
    cardPanel.hidden = true;
    cardToken++;
    cardBody.replaceChildren(); // drops a report's iframe with the card
    cardPanel.dataset.size = '';
    if (typeof unanchorCard === 'function') unanchorCard();
}
must('card-close').addEventListener('click', closeCard);
document.addEventListener('keydown', e => {
    if (e.key === 'Escape') closeCard();
});

// Inactivity timer. The countdown starts when real content first appears and is NOT restarted by a live refresh (the 3 s
// log cards would push it back forever). Touching the panel - a click, a key, the wheel - restarts it, so a card being
// read or typed into stays open. A "Loading..." placeholder never counts. The Escape key and the X still close at once.
// ms is a number or a function read each time the timer arms (the card's time depends on what it holds).
function autoClose(panel, body, close, ms = CARD_MS) {
    let tm = null;
    const stopTimer = () => {
        clearTimeout(tm);
        tm = null;
    };
    const arm = restart => {
        if (panel.hidden) {
            stopTimer();
            return;
        }
        const only = body.children.length === 1 ? body.firstElementChild : null;
        // card-loading, not card-dim: card-dim is also every one-line note ("Please wait a moment...", errors), and those must close
        if (only && only.classList.contains('card-loading')) {
            stopTimer();
            return;
        }
        if (tm && !restart) return;
        stopTimer();
        tm = setTimeout(
            () => {
                tm = null;
                close();
            },
            typeof ms === 'function' ? ms() : ms
        );
    };
    new MutationObserver(() => {
        stopTimer();
        arm(true);
    }).observe(panel, { attributes: true, attributeFilter: ['hidden'] });
    new MutationObserver(() => arm(false)).observe(body, { childList: true });
    ['pointerdown', 'keydown', 'wheel'].forEach(ev =>
        panel.addEventListener(
            ev,
            () => {
                if (tm) arm(true);
            },
            { passive: true }
        )
    );
}
autoClose(cardPanel, cardBody, closeCard, () => cardCloseMs);

// ===== The Great Debate panel (right side) =====

// A panel of its own, not the card: the debate needs a live textarea, a button and streamed turns, and stays open five minutes.
// It has its own token so a close (or a newer open) stops a stale debate stream from writing into the page.
const debateBody = must('debate-body');
const debateTitle = must('debate-title');
let debateToken = 0;
let debateAbort = null; // aborts the streaming /oracle/debate request when the panel closes or reopens
function abortDebateStream() {
    if (debateAbort) {
        debateAbort.abort();
        debateAbort = null;
    }
}
function openDebatePanel() {
    abortDebateStream();
    debateTitle.textContent = 'Great Debate';
    debatePanel.hidden = false;
    if (typeof panelHold === 'function') panelHold('debate', 'great-debate'); // its node stays lit while it is open
    scheduleRightColumnSync(); // position it now rather than after the next resize
    fitCamera(500); // a no-op in shell-seams.js; kept so the call sites stay
    return ++debateToken;
}
function closeDebate() {
    abortDebateStream();
    debatePanel.hidden = true;
    if (typeof panelRelease === 'function') panelRelease('debate');
    debateToken++;
    fitCamera(500);
}
must('debate-close').addEventListener('click', closeDebate);
autoClose(debatePanel, debateBody, closeDebate, DEBATE_CARD_MS);
