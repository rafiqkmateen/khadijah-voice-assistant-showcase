// ===== Network Doctor alert =====

// Network Doctor's node is flagged while its saved device list is fresh (2 hours or newer) and holds a red device: a new
// device not trusted or ignored (node.alert, read by bridge-cards.js: System blinks
// red in the menu, and the node's pin and tile; node.redCount is the count on the tile). Nothing is scanned here: the
// page only reads the list Network Doctor saves every 30 minutes (GET /api/network-doctor/devices), first once the
// server says everything is up (/api/ready), then every few minutes. The card's Trust and Rescan tell it at once.
const ndNode = GRAPH.nodes.find(n => n.id === 'network-doctor') || null;
const DEVICES_ALERT_EVERY_MS = 5 * 60 * 1000;

function ndAlertFrom(saved) {
    if (!ndNode) return;
    const s = saved && typeof saved === 'object' ? saved : {};
    ndNode.alert = !!(s.ok && s.alert);
    ndNode.redCount = typeof s.red_count === 'number' ? s.red_count : 0;
}

async function refreshDevicesAlert() {
    try {
        ndAlertFrom(await getJSON('/api/network-doctor/devices'));
    } catch (e) {
        /* the server is away: keep the last answer; the next read tries again */
    }
}
// While the server does not answer at all, the ready check backs off: 2 s, then 4, 8, 16 and at most 30 s (2 s beats sat out);
// any answer brings back the 2 s check.
function startReadyRefreshes() {
    let skip = 0;
    let backoff = 0;
    const waiter = Scheduler.every(
        async () => {
            if (skip > 0) {
                skip--;
                return;
            }
            let r = null;
            try {
                r = await api('/api/ready', { timeoutMs: 5000 });
            } catch (e) {
                backoff = backoff ? Math.min(backoff * 2 + 1, 14) : 1; /* no answer: wait longer, at most 30 s */
                skip = backoff;
                return;
            }
            backoff = 0;
            if (!r || !r.all) return;
            waiter.stop();
            await refreshDevicesAlert();
            Scheduler.every(refreshDevicesAlert, DEVICES_ALERT_EVERY_MS);
            await refreshClaudeLimit();
            Scheduler.every(refreshClaudeLimit, CLAUDE_LIMIT_EVERY_MS);
            await refreshGeminiLimit();
            Scheduler.every(refreshGeminiLimit, CLAUDE_LIMIT_EVERY_MS); // the same timing as Claude's
        },
        2000,
        { firstMs: 2000 }
    );
}
