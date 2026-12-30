// The Adobe Premiere Pro card (the `premiere` node, only on a copy made by Setup). Opening it asks this server to start the
// program and says what happened: opening, already open, or why not. For now it only opens the program; nothing in it is read
// or changed. Loaded before cards.js (NODE_OPEN names openPremiere).

const PREMIERE_TIMEOUT_MS = 15000;

async function openPremiere(n) {
    const tk = openPanel(n.label, 'Looking for Adobe Premiere Pro...', n.id);
    let r;
    try {
        r = await api('/api/premiere-pro/open', { method: 'POST', json: {}, timeoutMs: PREMIERE_TIMEOUT_MS });
    } catch (e) {
        const refused = e instanceof ApiError && e.status === 403;
        r = { ok: false, note: refused ? 'The server refused the request, so Adobe Premiere Pro was not opened.' : 'Could not reach the server.' };
    }
    if (tk !== cardToken) return;
    const words = r.note || (r.ok ? 'Adobe Premiere Pro is opening.' : 'Adobe Premiere Pro could not be opened.');
    showCard(tk, el('div', r.ok ? 'card-txt' : 'card-l', words));
}
