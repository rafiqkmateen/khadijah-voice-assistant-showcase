// ===== Gemini Usage =====

// The Gemini app's plan limits (your phone and website use, on your plan), as Google's usage page shows them, and Khadijah's
// own Gemini calls. The server reads Google's page (services/gemini_usage_scrape.py) only when this card opens on numbers more
// than 5 minutes old, never in the background; when Google asks for it, a browser window opens on screen for you to sign in to Google
// yourself. The node is marked like Claude Usage (node.limit) while a limit is at 90% or more, from the saved numbers only
// (/api/gemini-limit-flag). A number the page did not give reads "not set", never 0. Requirements: docs/project/ai-section-spec.md.
const geminiNode = GRAPH.nodes.find(n => n.id === 'gemini-usage') || null;
const GEMINI_REFRESH_LOOK_MAX = 72; // six minutes: a read may wait five for your Google sign-in
const GEMINI_PLAN_URL = 'https://gemini.google.com/usage'; // Google's Usage Limits page (Settings, Usage Limits)
const GEMINI_API_URL = 'https://aistudio.google.com/usage'; // Google AI Studio's usage page for API keys

async function refreshGeminiLimit() {
    if (!geminiNode) return;
    try {
        const d = await getJSON('/api/gemini-limit-flag');
        if (!d || !d.ok) return;
        const text = Array.isArray(d.hot) && d.hot.length ? d.hot.join(' and ') : '';
        const pct = text && typeof d.pct === 'number' ? d.pct : null;
        if (text === (geminiNode.limit || '') && pct === (geminiNode.limitPct ?? null)) return;
        geminiNode.limit = text;
        geminiNode.limitPct = pct;
        geminiNode.limitWho = 'Gemini'; // the menu reads "Gemini 95%" when it is the higher of the two
        if (typeof shBus !== 'undefined') shBus.emit('flag');
    } catch (e) {
        /* the next look tries again */
    }
}

// The card's content from one /api/gemini-usage answer.
function geminiUsageBox(d) {
    const s = d.snapshot || {};
    const pct = x => (typeof x === 'number' ? x + '%' : 'not set');
    const hot = x => typeof x === 'number' && x >= CLAUDE_LIMIT_RED_PCT;
    const lim = x => (hot(x) ? 'card-limit' : '');
    const bar = x => {
        const b = thinBar(typeof x === 'number' ? Math.max(0, Math.min(100, x)) : 0);
        if (hot(x)) b.classList.add('card-limit');
        return b;
    };
    const count = n => (typeof n === 'number' ? n.toLocaleString('en-US') : 'not set');
    const box = el('section', 'card-team');

    box.append(el('div', 'card-div', 'Plan limits' + (d.stale ? ' ' + d.stale : '')));
    if (d.why) box.append(el('div', 'card-txt', d.why));
    box.append(cardRow('Current session (5 hours)', pct(s.session_pct), lim(s.session_pct)), bar(s.session_pct));
    box.append(el('div', 'card-dim', 'Resets ' + (s.session_resets || 'not set')));
    box.append(cardRow('This week', pct(s.week_pct), lim(s.week_pct)), bar(s.week_pct));
    box.append(el('div', 'card-dim', 'Resets ' + (s.week_resets || 'not set')));
    box.append(el('div', 'card-dim', d.age || ''));
    if (d.refreshing) box.append(el('div', 'card-dim', 'Reading Google\'s usage page. If her browser window opens, sign in to Google there.'));

    box.append(el('div', 'card-div', "Khadijah's own"));
    const own = d.own;
    if (own) {
        box.append(cardRow('Gemini calls', count(own.turns)));
        box.append(cardRow('Tokens in / out', count(own.input_tokens) + ' / ' + count(own.output_tokens)));
        box.append(cardRow('Cost', typeof own.usd === 'number' ? '$' + own.usd.toFixed(2) : 'not set'));
        box.append(el('div', 'card-dim', 'Counted ' + (own.since_label || '') + ', priced from her price list'));
    } else box.append(el('div', 'card-dim', d.own_note || 'Not counted yet.'));

    // each opens Google's own page in a new tab only when pressed; the tab gets no way back to her page
    const tab = url => () => window.open(url, '_blank', 'noopener,noreferrer');
    box.append(cardButton('Plan limits', tab(GEMINI_PLAN_URL)), cardButton('API usage', tab(GEMINI_API_URL)));
    return box;
}

async function openGemini() {
    const tk = openPanel('Gemini Usage', 'Reading your Gemini usage...', 'gemini-usage');
    try {
        let d = await getJSON('/api/gemini-usage');
        // The server reads Google's page only when this card opens on old numbers. While that runs (your sign-in included),
        // look again every 5 s as long as this card is still the one on screen.
        for (let i = 0; ; i++) {
            if (d.ok) {
                showCard(tk, geminiUsageBox(d));
                refreshGeminiLimit();
            } else noteCard(tk, d.note || 'Gemini usage unavailable.');
            if (!d.refreshing || i >= GEMINI_REFRESH_LOOK_MAX || tk !== cardToken) break;
            await new Promise(r => setTimeout(r, CLAUDE_REFRESH_LOOK_MS));
            if (tk !== cardToken) break;
            d = await getJSON('/api/gemini-usage');
        }
    } catch (e) {
        noteCard(tk, 'Could not reach the server.');
    }
}

