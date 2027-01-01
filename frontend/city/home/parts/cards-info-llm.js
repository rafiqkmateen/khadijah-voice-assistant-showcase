// ===== Static cards =====

function openInfo(n) {
    const tk = openPanel(n.label, undefined, n.id);
    showCard(tk, el('div', 'card-dim', n.type === 'tbu' ? 'TBU. Not assigned yet.' : n.excerpt));
}

// The LLM card, titled as its tag: the written assessment is llm-assessment.js (fixed, loaded before this file); the button below it
// reads eight public feeds through the server when it is pressed (CL-044, services/llm_watch.py) and changes nothing above it.
function openLocalLLM() {
    const tk = openPanel(nodeTitle('local-llm'), undefined, 'local-llm');
    const box = el('section', 'card-team');
    LLM_ASSESSMENT.forEach(section => {
        box.append(el('div', 'card-div', section.title));
        const ul = el('ul', 'card-bullets');
        section.items.forEach(item => {
            const li = el('li', '', item.text);
            if (item.url) {
                const a = el('a', 'card-link', 'source');
                a.href = item.url;
                a.target = '_blank';
                a.rel = 'noopener noreferrer';
                li.append(' ', a);
            }
            ul.append(li);
        });
        box.append(ul);
    });
    box.append(el('div', 'card-div', 'Bottom line'), el('div', 'card-txt', LLM_BOTTOM_LINE), el('div', 'card-dim', LLM_CHECKED_NOTE));
    box.append(el('div', 'card-div', 'What is new'));
    const button = el('button', 'card-btn', 'Check for new items');
    const out = el('div', 'llm-watch-out');
    button.addEventListener('click', () => llmWatchPress(button, out));
    box.append(button, out);
    showCard(tk, box);
}

// An address from a feed is used only when it is https and on the source's own site (or a subdomain of it); otherwise ''.
function llmSafeLink(url, site) {
    try {
        const u = new URL(url);
        const host = u.hostname.toLowerCase();
        return u.protocol === 'https:' && (host === site || host.endsWith('.' + site)) ? u.href : '';
    } catch (e) {
        return '';
    }
}

// The server's answer as plain rows, in the server's order (newest first); a link that fails llmSafeLink becomes ''.
function llmWatchRows(data) {
    return (data && Array.isArray(data.sources) ? data.sources : []).map(s => ({
        name: String(s.name || ''),
        page: llmSafeLink(s.page, s.site),
        note: String(s.note || ''),
        items: (Array.isArray(s.items) ? s.items : []).map(i => ({
            title: String(i.title || ''),
            url: llmSafeLink(i.link, s.site),
            date: String(i.date || '')
        }))
    }));
}

// Every title goes in as text, never as markup; every link opens in a new tab.
function llmWatchView(data) {
    const wrap = el('div', 'llm-watch');
    wrap.dataset.asWritten = ''; // headlines: not renamed
    if (!data || data.ok === false) {
        wrap.append(el('div', 'card-dim', (data && data.note) || 'Could not check right now.'));
        return wrap;
    }
    llmWatchRows(data).forEach(row => {
        const head = el('div', 'card-div', row.page ? '' : row.name);
        if (row.page) {
            const a = el('a', 'card-link', row.name);
            a.href = row.page;
            a.target = '_blank';
            a.rel = 'noopener noreferrer';
            head.append(a);
        }
        wrap.append(head);
        if (row.note) wrap.append(el('div', 'card-dim', row.note));
        const ul = el('ul', 'card-bullets');
        row.items.forEach(item => {
            const li = el('li', '', item.date ? item.date + ' · ' : '');
            if (item.url) {
                const a = el('a', 'card-link', item.title);
                a.href = item.url;
                a.target = '_blank';
                a.rel = 'noopener noreferrer';
                li.append(a);
            } else {
                li.append(item.title);
            }
            ul.append(li);
        });
        if (row.items.length) wrap.append(ul);
    });
    if (data.cached) wrap.append(el('div', 'card-dim', 'Shown again from the last check, which is less than 15 minutes old.'));
    return wrap;
}

async function llmWatchPress(button, out) {
    button.disabled = true;
    out.replaceChildren(el('div', 'card-dim', 'Checking the sources…'));
    try {
        out.replaceChildren(llmWatchView(await getJSON('/graph/llm-watch', { method: 'POST', timeoutMs: 60000 })));
    } catch (e) {
        out.replaceChildren(el('div', 'card-dim', 'Could not reach the server.'));
    } finally {
        button.disabled = false;
    }
}
