// ===== Flush System Resources =====

// Flush System Resources: opening the card only lists what it would close, with the steps a run takes and a note that
// trimmed memory is taken back. Go closes it and shows the memory before and after; a button then shows how much came back.
// The last run (kept by the server) is shown at the top. While a run goes the card asks the server for its progress and
// ticks each step; the end is a result panel (a plain line, each step with what it did, the memory before and after).
const FLUSH_MARK = { done: '✓ ', working: '... ', later: '- ' };

function flushStepRows(box, steps) {
    steps.forEach(s => {
        const text = s.state === 'done' ? s.detail : s.label;
        box.append(el('div', s.state === 'done' ? 'card-txt' : 'card-dim', FLUSH_MARK[s.state] + text));
    });
}

function flushResultPanel(box, result) {
    box.append(el('div', 'card-div', 'What this run did'));
    box.append(el('div', 'card-txt', result.headline));
    flushStepRows(box, result.steps);
    const mb = n => Math.round(n).toLocaleString('en-US') + ' MB';
    box.append(cardRow('Free memory before', mb(result.free_before_mb)));
    box.append(cardRow('Free memory after', mb(result.free_after_mb)));
    box.append(cardRow('Gained', mb(result.gained_mb)));
}

async function openFlush() {
    const tk = openPanel('Flush System Resources', 'Listing what is running...', 'flush-resources');
    try {
        const d = await getJSON('/api/flush/scan', { method: 'POST', timeoutMs: 0 });
        if (!d.ok) return noteCard(tk, d.note || 'Flush System Resources is not available.');
        const box = el('section', 'card-team');
        const out = el('div', 'card-dim', '');
        const back = el('div', 'card-dim', '');
        const lastRun = el('div', 'card-dim', d.last_run ? 'Last run ' + d.last_run.when.replace('T', ' ') + ': ' + d.last_run.report : '');
        if (d.last_run) box.append(lastRun);
        box.append(el('div', 'card-txt', d.line));
        if (d.steps && d.steps.length) bulletSection(box, 'What a run does', d.steps);
        if (d.caveat) box.append(el('div', 'card-dim', d.caveat));
        if (d.programs.length || (d.helpers && d.helpers.count)) {
            box.append(
                cardButton('Go', async () => {
                    const pressed = Date.now();
                    out.textContent = 'Windows will ask for permission. Press Yes on the screen.';
                    const live = el('div', 'card-team card-noline', '');
                    box.append(live);
                    let polling = true;
                    let shown = false;
                    // Draw the end of the run once: the result panel, or the reason there is none.
                    const show = r => {
                        if (shown) return;
                        shown = true;
                        polling = false;
                        live.remove();
                        out.textContent = r.ok && r.result ? '' : r.ok ? r.report : r.note;
                        if (r.ok) lastRun.remove(); // its old memory would stand above the new result
                        if (r.ok && r.result) flushResultPanel(box, r.result);
                        if (r.ok) {
                            box.append(
                                cardButton('How much came back?', async () => {
                                    const f = await getJSON('/api/flush/free', { method: 'POST' });
                                    back.textContent = f.ok ? f.line : f.note;
                                }),
                                back
                            );
                        }
                    };
                    // A run closes the browser's own helpers, and that can cut this page's connection so the answer to Go
                    // never arrives. The run still finished and was saved, so look the saved result up.
                    const lookUp = async () => {
                        for (let i = 0; i < 20; i++) {
                            try {
                                const f = await getJSON('/api/flush/free', { method: 'POST' });
                                if (f.ok && Date.parse(f.when) >= pressed - 5000) return { ok: true, report: f.report, result: f.result };
                            } catch (e2) {
                                // still reconnecting: try again
                            }
                            await new Promise(res => setTimeout(res, 3000));
                        }
                        return { ok: false, note: 'I could not find the result. Open this card again; the top shows the last run.' };
                    };
                    // Progress ends the wait: when the server says finished, show the saved result even if no answer came.
                    const watch = async () => {
                        let active = false;
                        while (polling && tk === cardToken) {
                            try {
                                const p = await getJSON('/api/flush/progress', { method: 'POST' });
                                if (polling && p.ok && (p.state === 'waiting' || p.state === 'running')) active = true;
                                if (polling && p.ok && active && p.state !== 'waiting') out.textContent = '';
                                if (polling && p.ok && p.state !== 'idle' && (active || p.state !== 'finished')) {
                                    live.replaceChildren();
                                    if (p.line) live.append(el('div', 'card-dim', p.line));
                                    flushStepRows(live, p.steps);
                                }
                                if (polling && p.ok && active && p.state === 'finished') {
                                    show(await lookUp());
                                    return;
                                }
                            } catch (e) {
                                // the run can cut the connection for a moment: ask again
                            }
                            await new Promise(res => setTimeout(res, 1500));
                        }
                    };
                    watch();
                    try {
                        show(await getJSON('/api/flush/run', { method: 'POST', json: { go: true }, timeoutMs: 0 }));
                    } catch (e) {
                        // Lost the connection while it ran: the progress watch above, or this lookup, finds the result.
                        if (!shown) out.textContent = 'Lost the connection while it ran. Looking up what happened...';
                        show(await lookUp());
                    }
                })
            );
        }
        box.append(out);
        showCard(tk, box);
    } catch (e) {
        noteCard(tk, 'Could not reach the server.');
    }
}

