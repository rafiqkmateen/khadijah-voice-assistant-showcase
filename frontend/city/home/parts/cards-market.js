// The market report cards: the broker nodes and the all-accounts node. One of the card files of the home page; card-system.js is
// the machinery (openPanel, showCard, the timers) and cards.js, loaded last, maps each node's `type` to its opener.

// ===== Brokers and the all-accounts node =====

// The report is drawn inside the card at the node, in a sandboxed iframe: it passes through Claude-generated HTML, so scripts in it
// stay inert. allow-same-origin lets this page read the iframe's real height after it loads; allow-scripts is deliberately NOT
// there and must never be.
const REPORT_CSP = "default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'";
// Transparent page and a dark table header: the card is clear glass, so nodes show through behind the tables.
const REPORT_BASE_CSS =
    'html,body{margin:0;background:transparent;color:#cfe3f5;font:13px/1.45 Segoe UI,Arial,sans-serif}' +
    'body{padding:4px 0 6px}table{border-collapse:collapse;width:100%}' +
    'th,td{border:1px solid #1a3a5c;padding:4px 8px;text-align:left}th{background:#0d1b2a;color:#4a9eff}' +
    'h1,h2,h3,h4{color:#4a9eff;margin:12px 0 6px}hr{border:0;border-top:1px solid #1a3a5c}' +
    'pre{white-space:pre-wrap;word-break:break-word;margin:0;font:12px/1.45 Consolas,monospace}';

// The report's iframe. Its height is set to the report's own once it has loaded, and the card's body scrolls it (the card is
// capped at the window's height in her-cards.css). runId goes back to the server so a spoken check knows the report was drawn.
function reportFrame(reportHtml, runId) {
    const frame = document.createElement('iframe');
    frame.setAttribute('sandbox', 'allow-same-origin');
    frame.title = 'Report';
    frame.addEventListener(
        'load',
        () => {
            wsSend({ type: 'market_rendered', id: runId });
            try {
                // body.scrollHeight, not documentElement's: that is never smaller than the iframe's own height, so a short report
                // could never shrink the card.
                const doc = frame.contentDocument;
                if (doc && doc.body) frame.style.height = Math.ceil(doc.body.scrollHeight) + 'px';
            } catch (e) {
                /* unreadable: the stylesheet's default height stays, never too small */
            }
        },
        { once: true }
    );
    frame.srcdoc =
        '<!DOCTYPE html><html><head>' +
        '<meta http-equiv="Content-Security-Policy" content="' +
        REPORT_CSP +
        '">' +
        '<meta charset="utf-8"><style>' +
        REPORT_BASE_CSS +
        '</style></head><body>' +
        String(reportHtml) +
        '</body></html>';
    return frame;
}

// Shows a report in the card at its node. runId is 'node-<node id>' from a click; a spoken check (market/voice.py) sends a run id
// of its own and always checks every account, so it belongs to the all-accounts node. tk: the card already open for a click's
// progress line; a spoken report opens its own.
function showMarketReport(reportHtml, runId, tk) {
    const m = /^node-(.+)$/.exec(String(runId || ''));
    const id = m ? m[1] : 'portfolio-status';
    if (tk === undefined || tk !== cardToken) {
        const n = GRAPH.nodes.find(x => x.id === id);
        tk = openPanel(n ? n.label : 'Portfolio report', undefined, id);
    }
    cardCloseMs = REPORT_CARD_MS;
    setCardSize('wide');
    showCard(tk, reportFrame(reportHtml, runId));
}

let brokerBusy = false;
async function openBroker(n) {
    if (brokerBusy) return;
    brokerBusy = true;
    const tk = openPanel(n.label, n.wait || 'Checking your live portfolio... this can take up to a minute.', n.id); // n.wait: a node whose run is longer says so
    if (typeof panelHold === 'function') panelHold('work', n.id); // its node stays lit and its links stream light while it works
    try {
        const d = await api('/graph/query/' + encodeURIComponent(n.id), { method: 'POST', timeoutMs: 0 }); // a live check can take about a minute; a tool's report run several
        // The report (or a note) goes only to the card still waiting for it: if that card was closed, or another opened, while the
        // check ran, the late answer is dropped, as every card's is (R-SCR-23).
        if (tk !== cardToken) return;
        if (d.ok && d.html) showMarketReport(d.html, 'node-' + n.id, tk);
        else noteCard(tk, d.note || 'No report available.');
    } catch (e) {
        if (e instanceof ApiError && e.status === 404)
            noteCard(tk, 'The server does not know this node yet. It needs the latest server update.');
        else if (e instanceof ApiError && e.status) noteCard(tk, 'The server returned HTTP ' + e.status + '.');
        else noteCard(tk, 'Could not reach the server.');
    } finally {
        if (typeof panelRelease === 'function') panelRelease('work'); // a report's card keeps its node lit from here (panelRelease in shell-views.js)
        brokerBusy = false;
    }
}

