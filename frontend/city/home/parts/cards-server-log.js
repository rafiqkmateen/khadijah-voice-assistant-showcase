// ===== The two live log cards =====

const LOG_POLL_MS = 3000;
function openLogCard(url, tk) {
    const render = (lines, errText) => {
        if (tk !== cardToken) return;
        if (errText) {
            noteCard(tk, errText);
            return;
        }
        const box = el('div', 'card-log');
        lines.forEach(ln => box.append(el('div', 'card-log-line', ln)));
        showCard(tk, box);
        box.scrollTop = box.scrollHeight;
    };
    const poll = async () => {
        if (tk !== cardToken) return;
        try {
            const d = await getJSON(url, { timeoutMs: 8000 });
            if (!d.ok) render(null, d.note || 'Log unavailable.');
            else render(d.lines);
        } catch (e) {
            render(null, 'Could not reach the server.');
        }
    };
    poll();
    // Scheduler: never two polls at once, none while the tab is hidden, and the job ends with the card.
    const job = Scheduler.every(async () => {
        if (tk !== cardToken) {
            job.stop();
            return;
        }
        await poll();
    }, LOG_POLL_MS);
}

function openServerLog() {
    openLogCard('/api/khadijah-log', openPanel(nodeTitle('server-info'), 'Reading the live log...', 'server-info'));
}

