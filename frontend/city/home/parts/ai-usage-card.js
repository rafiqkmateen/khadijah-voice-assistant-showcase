// Usage cards for ChatGPT, Grok, DeepSeek and Muse (services/ai_usage.py, GET /api/ai-usage/<ai>): the use counted here, and
// only the figures the company itself gave, as the server words them. Looks like the Claude Usage card (card-system.js helpers).
// Loaded after cards.js, whose NODE_OPEN table this adds the 'aiusage' type to. Every word is set as text, never as markup.
'use strict';

function aiUsageBox(d) {
    const box = el('section', 'card-team');
    const count = n => (typeof n === 'number' ? n.toLocaleString('en-US') : 'not set');
    if (d.note) box.append(el('div', 'card-dim', String(d.note))); // the saved count cannot be read just now
    else if (d.turns) {
        box.append(cardRow('Calls', count(d.turns)));
        box.append(cardRow('Tokens', count(d.tokens)));
        box.append(cardRow('Cost', typeof d.usd === 'number' ? '$' + d.usd.toFixed(2) : 'not set'));
        box.append(el('div', 'card-dim', 'Since ' + String(d.since || '')));
    } else box.append(el('div', 'card-dim', 'No calls to ' + String(d.name || '') + (d.since ? ' since ' + String(d.since) : ' yet') + '.'));
    (Array.isArray(d.lines) ? d.lines : []).forEach(line => {
        if (line && typeof line.text === 'string') box.append(el('div', 'card-txt', line.text));
    });
    return box;
}

async function openAiUsage(n) {
    const ai = String(n.id || '').replace(/-usage$/, '');
    const tk = openPanel(n.label || 'Usage', 'Reading usage...', n.id);
    try {
        const d = await getJSON('/api/ai-usage/' + encodeURIComponent(ai));
        if (tk !== cardToken) return;
        if (d && d.ok) showCard(tk, aiUsageBox(d));
        else noteCard(tk, (d && d.note) || 'Usage unavailable.');
    } catch (e) {
        noteCard(tk, 'Could not reach the server.');
    }
}

NODE_OPEN.aiusage = openAiUsage;
