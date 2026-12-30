// The City's Home view, hooked to what her own Home shows. Plain browser script, loaded after The City's own script.
//
// Her Home (shell-home.js) puts one live mark on a node: a usage node wears a red halo while its session or week limit is at
// 90% or more (cards.js refreshClaudeLimit and refreshGeminiLimit set node.limit). This bridge gives City's Home tags the same
// mark, from the same endpoints and on the same timing: wait for GET /api/ready to say "all", then GET /api/claude-limit-flag
// and GET /api/gemini-limit-flag at once and every 5 minutes. Each node keeps its own mark: the class "is-limit" on
// #hpins .hpin[data-node="claude-usage"] or [data-node="gemini-usage"]; City's look for it is one CSS rule the integrator adds
// (NOTES-home.md). Server down or not ready, or one answer failing: nothing changes on screen for that node and it retries
// quietly. While her server does not answer at all, the ready check backs off: 2 s, then 4, 8, 16 and at most 30 s between
// asks; any answer brings back 2 s.
//
// Not touched here: how and when the Home tags show or hide (#hpins style, .live, body.panelOpen: the menu bridge), the title,
// the place name, the clock, the pill (the chat bridge), the machine readout (the machine bridge).

window.CityBridge = window.CityBridge || {};
window.CityBridge.home = (function () {
    const READY_URL = '/api/ready';
    const READY_EVERY_MS = 2000; // cards.js startReadyRefreshes: the ready check every 2 s
    const LIMIT_EVERY_MS = 5 * 60 * 1000; // cards.js CLAUDE_LIMIT_EVERY_MS, for both flags
    const READY_MAX_MS = 30000; // the longest wait between ready checks while her server does not answer
    const MAX_SKIP = READY_MAX_MS / READY_EVERY_MS - 1; // the ready check runs on the 2 s beat; backing off skips beats
    const TIMEOUT_MS = 5000; // her api('/api/ready', { timeoutMs: 5000 })
    const MARK = 'is-limit';
    // each usage node and the flag it wears (AI section spec G7: Claude's and Gemini's tags alike, each for its own limit)
    const LIMITS = [
        { node: 'claude-usage', url: '/api/claude-limit-flag' },
        { node: 'gemini-usage', url: '/api/gemini-limit-flag' }
    ];

    let page = null;
    let hp = null; // City's #hpins
    let readyTimer = 0;
    let limitTimer = 0;
    let watcher = null;
    let state = {}; // node id -> { hot: the last answer said a limit is at 90% or more, known: an answer has come back since attach }
    let busy = false;
    let skip = 0; // 2 s beats still to sit out before the next ready check
    let backoff = 0; // how many beats the last failure sat out (0: her server answered last time)

    async function getJSON(url) {
        const ac = page.AbortController ? new page.AbortController() : null;
        const t = page.setTimeout(() => ac && ac.abort(), TIMEOUT_MS);
        try {
            const r = await page.fetch(url, { cache: 'no-store', signal: ac ? ac.signal : undefined });
            if (!r || !r.ok) return null;
            return await r.json();
        } finally {
            page.clearTimeout(t);
        }
    }

    // Puts the mark on each usage node's tag (or takes it off), from that node's own last answer. Only those tags, only that class.
    function paint() {
        if (!hp) return;
        for (const p of hp.querySelectorAll('.hpin')) {
            const s = p.dataset && state[p.dataset.node];
            if (s && s.known) p.classList.toggle(MARK, s.hot);
        }
    }

    async function lookOne(limit) {
        let d = null;
        try {
            d = await getJSON(limit.url);
        } catch (e) {
            return; // the next look tries again
        }
        if (!page || !d || !d.ok) return; // turned off, or nothing saved: leave this mark as it is (as cards.js does)
        state[limit.node] = { hot: Array.isArray(d.hot) && d.hot.length > 0, known: true };
    }

    async function limitTick() {
        if (!page) return;
        await Promise.all(LIMITS.map(lookOne));
        if (page) paint();
    }

    async function readyTick() {
        if (!page || busy || !readyTimer) return;
        if (skip > 0) {
            skip--; // backing off: this beat is sat out
            return;
        }
        busy = true;
        try {
            let r = null;
            try {
                r = await getJSON(READY_URL);
            } catch (e) {
                r = null; // server down
            }
            if (!page || !readyTimer) return;
            if (!r) {
                // No answer (down, blocked, an error page): wait twice as long as last time, at most 30 s.
                backoff = backoff ? Math.min(backoff * 2 + 1, MAX_SKIP) : 1;
                skip = backoff;
                return;
            }
            backoff = 0; // her server answered: back to the 2 s check
            if (!r.all) return;
            page.clearInterval(readyTimer);
            readyTimer = 0;
            limitTimer = page.setInterval(limitTick, LIMIT_EVERY_MS);
            await limitTick();
        } finally {
            busy = false;
        }
    }

    function attach(p) {
        detach();
        const el = p && p.document && p.document.getElementById('hpins');
        if (!el) return false;
        page = p;
        hp = el;
        // City's buildHome() fills #hpins once, the first time Home is shown: put the marks on when the tags arrive.
        if (page.MutationObserver) {
            watcher = new page.MutationObserver(paint);
            watcher.observe(hp, { childList: true });
        }
        readyTimer = page.setInterval(readyTick, READY_EVERY_MS);
        return true;
    }

    function detach() {
        if (page) {
            if (readyTimer) page.clearInterval(readyTimer);
            if (limitTimer) page.clearInterval(limitTimer);
        }
        if (watcher) watcher.disconnect();
        if (hp) for (const p of hp.querySelectorAll('.hpin')) p.classList.remove(MARK);
        page = hp = watcher = null;
        readyTimer = limitTimer = 0;
        state = {};
        busy = false;
        skip = backoff = 0;
    }

    return { attach, detach, _readyTick: readyTick, _limitTick: limitTick };
})();
