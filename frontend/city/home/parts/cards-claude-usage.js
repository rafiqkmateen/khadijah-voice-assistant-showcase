// ===== Claude Usage =====

// The Claude Usage node is marked (node.limit) while the session or the week is at 90% or more: a red halo on Home and a red dot in
// its row (and the limit's percentage and bar in the card are red, claudeUsageBox). The server answers from the saved snapshot only (/api/claude-limit-flag), so nothing is scraped in the background; the snapshot
// is refreshed whenever the Claude Usage card opens. The mark clears by itself once the limit resets.
const claudeNode = GRAPH.nodes.find(n => n.id === 'claude-usage') || null;
const CLAUDE_LIMIT_EVERY_MS = 5 * 60 * 1000;

async function refreshClaudeLimit() {
    if (!claudeNode) return;
    try {
        const d = await getJSON('/api/claude-limit-flag');
        if (!d || !d.ok) return;
        const text = Array.isArray(d.hot) && d.hot.length ? d.hot.join(' and ') : '';
        const pct = text && typeof d.pct === 'number' ? d.pct : null;
        if (text === (claudeNode.limit || '') && pct === (claudeNode.limitPct ?? null)) return;
        claudeNode.limit = text;
        claudeNode.limitPct = pct; // the highest percentage; the menu shows it beside AI (bridge-cards.js marks)
        claudeNode.limitWho = 'Claude'; // whose limit it is: the menu reads "Claude 93%"
        if (typeof shBus !== 'undefined') shBus.emit('flag');
    } catch (e) {
        /* the next look tries again */
    }
}

// A percentage at this mark or higher is drawn in red in the card (the same 90 as LIMIT_FLAG_PERCENT in services/usage.py, which marks the node).
const CLAUDE_LIMIT_RED_PCT = 90;

const CLAUDE_REFRESH_LOOK_MS = 5000;
const CLAUDE_REFRESH_LOOK_MAX = 24; // two minutes

// The card's content from one /api/claude-usage answer.
function claudeUsageBox(d) {
    const s = d.snapshot || {};
    const money = x => (typeof x === 'number' ? '$' + x.toFixed(2) : 'not set');
    const pct = x => (typeof x === 'number' ? x + '%' : 'not set');
    const hot = x => typeof x === 'number' && x >= CLAUDE_LIMIT_RED_PCT;
    // `limit` is true only for the three plan-limit bars; a product's share of the week is never red.
    const bar = (x, limit) => {
        const b = thinBar(typeof x === 'number' ? Math.max(0, Math.min(100, x)) : 0);
        if (limit && hot(x)) b.classList.add('card-limit');
        return b;
    };
    const lim = x => (hot(x) ? 'card-limit' : '');
    const box = el('section', 'card-team');

    if (s.pace_warning) box.append(el('div', 'card-row card-me', s.pace_warning));

    box.append(el('div', 'card-div', 'Plan limits' + (d.stale ? ' ' + d.stale : '')));
    box.append(cardRow('Current session', pct(s.session_pct), lim(s.session_pct)), bar(s.session_pct, true));
    box.append(el('div', 'card-dim', 'Resets ' + (s.session_resets || 'not set')));
    box.append(cardRow('This week', pct(s.week_pct), lim(s.week_pct)), bar(s.week_pct, true));
    box.append(el('div', 'card-dim', 'Resets ' + (s.week_resets || 'not set')));
    if (typeof s.fable_pct === 'number') {
        // Fable has its own weekly limit, separate from "This week"; the row is hidden when the page does not show it
        box.append(cardRow('Fable this week', pct(s.fable_pct), lim(s.fable_pct)), bar(s.fable_pct, true));
        box.append(el('div', 'card-dim', 'Separate weekly limit · Resets ' + (s.fable_resets || 'not set')));
    }
    if (s.limit_resets_text) box.append(el('div', 'card-dim', s.limit_resets_text));

    const cc = s.cloud_credit || {};
    box.append(el('div', 'card-div', 'Cloud session credits'));
    box.append(cardRow('Included credit', money(cc.left) + ' / ' + money(cc.total)));
    box.append(el('div', 'card-dim', 'Expires ' + (cc.expires_text || 'not set')));

    box.append(el('div', 'card-div', 'Usage credits'));
    box.append(cardRow('Remaining', money(s.usage_credits_remaining)));

    const ms = s.monthly_spend || {};
    box.append(el('div', 'card-div', 'Monthly spend'));
    box.append(cardRow('Spent this month', money(ms.spent)));
    box.append(el('div', 'card-dim', (ms.limit_text || 'not set') + (ms.auto_reload ? ' · Auto-reload on' : '')));

    const pu = s.product_usage || {};
    box.append(el('div', 'card-div', "This week's usage by product"));
    box.append(cardRow('Claude Code', pct(pu.claude_code_pct)), bar(pu.claude_code_pct));
    box.append(cardRow('Chats', pct(pu.chats_pct)), bar(pu.chats_pct));
    box.append(cardRow('Cowork', pct(pu.cowork_pct)), bar(pu.cowork_pct));
    box.append(cardRow('Other', pct(pu.other_pct)), bar(pu.other_pct));

    box.append(el('div', 'card-div', 'Khadijah API spend (live)'));
    // Claude alone since the day the saved total was split (AI section spec G10); the older total counted Gemini too
    const since = d.api_since_label ? 'Claude ' + d.api_since_label : 'Measured locally';
    box.append(
        d.api
            ? cardRow(since, '$' + d.api.usd.toFixed(2) + ' · ' + d.api.turns + ' turns')
            : el('div', 'card-dim', 'unavailable')
    );
    const before = d.api_before;
    if (before && typeof before.usd === 'number') {
        box.append(cardRow(before.label || 'Before', '$' + before.usd.toFixed(2) + ' · ' + before.turns + ' turns'));
    }
    box.append(el('div', 'card-dim', d.age || ''));
    if (d.refreshing) box.append(el('div', 'card-dim', 'Refreshing from claude.ai - this takes about a minute.'));
    // only on a copy made by Setup, with Claude's desktop app installed (routes/hud.py): its restart card, one press away
    if (d.restart === true) box.append(cardButton('Restart Claude', () => openRestartClaude()));
    return box;
}

async function openClaude() {
    const tk = openPanel('Claude Usage', 'Reading your usage snapshot...', 'claude-usage');
    try {
        let d = await getJSON('/api/claude-usage');
        // The server scrapes claude.ai only when this card opens on an old snapshot. While that runs, look again every 5 s
        // (two minutes at most) as long as this card is still the one on screen.
        for (let i = 0; ; i++) {
            if (d.ok) {
                showCard(tk, claudeUsageBox(d));
                refreshClaudeLimit();
            } else noteCard(tk, d.note || 'Usage unavailable.');
            if (!d.refreshing || i >= CLAUDE_REFRESH_LOOK_MAX || tk !== cardToken) break;
            await new Promise(r => setTimeout(r, CLAUDE_REFRESH_LOOK_MS));
            if (tk !== cardToken) break;
            d = await getJSON('/api/claude-usage');
        }
    } catch (e) {
        noteCard(tk, 'Could not reach the server.');
    }
}
