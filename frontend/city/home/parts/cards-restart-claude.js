// ===== Restart Claude =====

// Restart Claude: opening the card asks the question and closes nothing; Go runs it, then the card shows whether Claude is back.
// The slow results (not_back, not_closed) come about a minute after Go and the no-answer line at 70 s, so pressing Go gives
// the card a 3-minute close time until one of those lines is shown; after that a touch gives it the usual minute again.
// Opened and left alone, with Go never pressed, it closes in the usual minute like any other card.
const RESTART_CARD_MS = 3 * 60000;
async function openRestartClaude() {
    const tk = openPanel('Restart Claude', 'Asking...', 'restart-claude');
    try {
        const d = await getJSON('/api/claude-restart', { method: 'POST', json: {} });
        if (!d.ok) return noteCard(tk, d.note || 'Restart Claude is not available.');
        const box = el('section', 'card-team');
        const out = el('div', 'card-dim', '');
        // An end line is on the card: from now on it closes like any other card.
        const ended = text => {
            if (tk !== cardToken) return;
            out.textContent = text;
            cardCloseMs = CARD_MS;
        };
        box.append(el('div', 'card-txt', d.question));
        const go = cardButton('Go', async () => {
            try {
                const r = await getJSON('/api/claude-restart', { method: 'POST', json: { go: true } });
                out.textContent = r.message || r.note || '';
                if (!r.ok || !(r.started || r.already)) return ended(out.textContent); // nothing started, nothing to wait for
                // The service ends a restart with one of these; anything else means it is still going.
                const finished = ['back', 'not_back', 'not_closed'];
                for (let i = 0; i < 14 && tk === cardToken; i++) {
                    await new Promise(res => setTimeout(res, 5000));
                    const s = await getJSON('/api/claude-restart/status');
                    if (s.ok && finished.includes(s.status)) {
                        ended(s.message || (s.status === 'not_closed'
                            ? 'Claude was not closed, so it did not restart.'
                            : s.status === 'back' ? 'Claude is open again.'
                            : 'Claude closed but did not open again.'));
                        return;
                    }
                }
                ended('No answer on the restart yet. Look at Claude itself.');
            } catch (e) {
                ended('Could not reach the server.');
            }
        });
        // Go gives the long close time; set on the press, before the panel's own touch handler starts the timer again.
        ['pointerdown', 'keydown'].forEach(ev =>
            go.addEventListener(ev, () => {
                cardCloseMs = RESTART_CARD_MS;
            })
        );
        box.append(go);
        box.append(out);
        showCard(tk, box);
    } catch (e) {
        noteCard(tk, 'Could not reach the server.');
    }
}

