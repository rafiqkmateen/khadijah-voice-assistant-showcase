// ===== Great Debate =====

function debateTurn(m) {
    const who = m.final ? (m.consensus ? 'card-w' : 'card-l') : m.speaker === 'Skeptic' ? 'card-skeptic' : 'card-architect';
    const r = el('div', 'card-turn ' + who);
    r.append(el('b', '', m.speaker + ': '), document.createTextNode(m.text));
    return r;
}

// Streams the debate (one JSON object per line) into `log` until it ends or the panel closes.
async function streamDebate(text, tk, log) {
    abortDebateStream();
    debateAbort = new AbortController();
    const res = await api('/oracle/debate', { method: 'POST', json: { text }, raw: true, timeoutMs: 0, signal: debateAbort.signal });
    const reader = res.body.getReader();
    const dec = new TextDecoder();
    let buf = '';
    for (;;) {
        const { done, value } = await reader.read();
        if (done) break;
        if (tk !== debateToken) return; // the panel closed (or reopened) mid-stream: stop writing into stale DOM
        buf += dec.decode(value, { stream: true });
        let i;
        while ((i = buf.indexOf('\n')) >= 0) {
            const line = buf.slice(0, i);
            buf = buf.slice(i + 1);
            if (!line) continue;
            log.append(debateTurn(JSON.parse(line)));
            log.scrollTop = log.scrollHeight;
        }
    }
}

function openDebate() {
    const tk = openDebatePanel();
    const ta = el('textarea', 'card-input');
    ta.placeholder = 'Paste a plan of up to 2,000 characters. A builder and a skeptic will argue it until they agree.';
    // No maxLength: the box would cut a long pasted plan without a word. A plan over the limit is refused below,
    // with the reason, as the server refuses it (R-DEB-01).
    ta.setAttribute('aria-label', 'Plan to debate');
    const log = el('div', 'card-log');
    const go = cardButton('Start debate', async () => {
        const text = ta.value.trim();
        if (!text) return;
        log.replaceChildren();
        const length = Array.from(text).length; // counted as the server counts it, one per character
        if (length > 2000) {
            log.append(el('div', 'card-l', `The plan is ${length.toLocaleString('en-US')} characters, longer than 2,000; shorten it.`));
            return;
        }
        go.disabled = true;
        try {
            await streamDebate(text, tk, log);
        } catch (e) {
            const why = e && e.body && typeof e.body.error === 'string' ? e.body.error : 'Debate interrupted.';
            if (tk === debateToken && !(e && e.name === 'AbortError')) log.append(el('div', 'card-l', why));
        }
        if (tk === debateToken) go.disabled = false;
    });
    debateBody.replaceChildren(ta, go, log);
}

