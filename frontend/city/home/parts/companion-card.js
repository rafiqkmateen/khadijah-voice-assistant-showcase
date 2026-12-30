// The DRS Companion card (the `companion` node). Opening it asks this server to start DRS Companion through its Desktop
// shortcut; Companion then runs in its own window. Loaded before cards.js (NODE_OPEN names openCompanion).

const COMPANION_TIMEOUT_MS = 15000;

async function openCompanion(n) {
    const tk = openPanel(n.label, 'Opening DRS Companion...', n.id);
    let r;
    try {
        r = await api('/api/companion/open', { method: 'POST', json: {}, timeoutMs: COMPANION_TIMEOUT_MS });
    } catch (e) {
        const status = e instanceof ApiError ? e.status : 0;
        const said = status === 403 ? 'The server refused the request' : 'The server answered with an error (HTTP ' + status + ')';
        r = { ok: false, note: status ? said + ', so DRS Companion was not opened.' : 'Could not reach the server.' };
    }
    if (tk !== cardToken) return;
    const words = r.ok ? 'DRS Companion is opening in its own window.' : r.note || 'DRS Companion could not be started.';
    showCard(tk, el('div', r.ok ? 'card-txt' : 'card-l', words));
}
