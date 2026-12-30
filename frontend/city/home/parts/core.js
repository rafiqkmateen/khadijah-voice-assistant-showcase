// Core helpers shared by every page script: api(), Scheduler, must(), the screen-profile helpers, the one resize
// dispatcher, isTypingTarget() and the node-logo lookup. Loaded right after graph-nodes.js (index.html; that file
// only holds data), so every later file calls these by bare name. Classic deferred script in the shared global scope: no module,
// no IIFE around the file (CLAUDE.md).

// How long after a reply ends (or a WhatsApp send) the microphone waits before it listens again.
const MIC_REARM_MS = 500;

// ---- must(): static element lookup ---------------------------------------------------------------
// A missing id is a bug in index.html, so it fails loudly at load instead of being guarded at every use.
// Elements created at run time (report logo chip, paused overlay, agenda grid) are looked up with getElementById.
function must(id) {
    const e = document.getElementById(id);
    if (!e) throw new Error('index.html is missing #' + id);
    return e;
}

// ---- api(): the one fetch wrapper ----------------------------------------------------------------
// Resolves with the parsed JSON body. A non-2xx answer throws ApiError(status, body); a timeout throws ApiError(0);
// a caller's own abort (opts.signal) passes through as the browser's AbortError. Options: method, json (object sent as
// the JSON body), timeoutMs (default 20000, 0 = none), signal, raw (resolve with the Response, for streams), cache.
class ApiError extends Error {
    constructor(status, body, message) {
        super(message || 'HTTP ' + status);
        this.name = 'ApiError';
        this.status = status;
        this.body = body;
    }
}
async function api(path, opts = {}) {
    const { method = 'GET', json, body, contentType, timeoutMs = 20000, signal, raw = false, cache } = opts;
    const ctrl = new AbortController();
    let timedOut = false;
    const timer = timeoutMs
        ? setTimeout(() => {
              timedOut = true;
              ctrl.abort();
          }, timeoutMs)
        : null;
    const onCallerAbort = () => ctrl.abort();
    if (signal) {
        if (signal.aborted) ctrl.abort();
        else signal.addEventListener('abort', onCallerAbort, { once: true });
    }
    const init = { method, signal: ctrl.signal };
    if (cache) init.cache = cache;
    if (json !== undefined) {
        init.headers = { 'Content-Type': 'application/json' };
        init.body = JSON.stringify(json);
    } else if (body !== undefined) {
        init.headers = { 'Content-Type': contentType || 'application/octet-stream' }; // a recorded clip (speech-input.js)
        init.body = body;
    }
    try {
        const res = await fetch(path, init);
        if (!res.ok) {
            let body = null;
            try {
                body = await res.json();
            } catch (e) {
                /* the error page was not JSON */
            }
            throw new ApiError(res.status, body);
        }
        if (raw) return res;
        return await res.json();
    } catch (e) {
        if (e instanceof ApiError) throw e;
        if (timedOut) throw new ApiError(0, null, 'Timed out after ' + Math.round(timeoutMs / 1000) + ' s');
        throw e;
    } finally {
        if (timer) clearTimeout(timer);
        if (signal) signal.removeEventListener('abort', onCallerAbort); // a long-lived signal must not collect one listener per call
    }
}

// ---- Scheduler: repeating jobs that never overlap themselves and sleep while the tab is hidden ----------
// every(fn, ms, { pauseWhenHidden = true, firstMs = ms }) -> job with stop(). The next wait starts after fn finishes.
// stopAll() ends every one of them.
const Scheduler = {
    jobs: new Set(),
    every(fn, ms, opts = {}) {
        const { pauseWhenHidden = true, firstMs = ms } = opts;
        const job = { timer: null, stopped: false, waiting: false };
        const tick = async () => {
            job.timer = null;
            if (job.stopped) return;
            if (pauseWhenHidden && document.hidden) {
                job.waiting = true; // resumed by the visibilitychange listener below
                return;
            }
            job.waiting = false;
            try {
                await fn();
            } catch (e) {
                console.warn('Scheduled job failed:', e && e.message);
            }
            if (!job.stopped) job.timer = setTimeout(tick, ms);
        };
        job.resume = () => {
            if (job.waiting && !job.stopped) tick();
        };
        job.stop = () => {
            job.stopped = true;
            clearTimeout(job.timer);
            Scheduler.jobs.delete(job);
        };
        Scheduler.jobs.add(job);
        job.timer = setTimeout(tick, firstMs);
        return job;
    },
    stopAll() {
        [...Scheduler.jobs].forEach(j => j.stop());
    }
};
document.addEventListener('visibilitychange', () => {
    if (!document.hidden) [...Scheduler.jobs].forEach(j => j.resume());
});

// ---- Settings the server sends in its `hello` message (bridge-cards.js fills these in) -------------------
// Declared here, in the first script to load, so no later file ever reads one before it exists.
const appConfig = { googleNewsAuthuser: '', dateOrder: 'mdy' };

// localDate() removed with the old home page, 2026-11-19; the code is in git before the commit that removed it.

// ---- Screen profile: the 16" laptop is "narrow", everything else (the 49") is "wide" ------------------
// The same 1800 px breakpoint stands in an @media block of city.css; JS asks isNarrow() instead of repeating the query.
// <html data-profile="narrow|wide"> mirrors it for the console and any future CSS.
const PROFILE_NARROW_QUERY = '(max-width: 1800px)';
const _narrowMQ = window.matchMedia(PROFILE_NARROW_QUERY);
function isNarrow() {
    return _narrowMQ.matches;
}
function syncProfileAttr() {
    document.documentElement.dataset.profile = isNarrow() ? 'narrow' : 'wide';
}
syncProfileAttr();
_narrowMQ.addEventListener('change', syncProfileAttr);

// ---- One resize dispatcher: rAF-coalesced, fixed order (low number first) ------------------------------
// Handlers run low number first: her globe (15), the Mission Planner map (60).
const _resizeHandlers = [];
// Returns a function that takes the handler off again, for a handler that belongs to something short-lived.
function onResize(fn, order = 50) {
    const handler = { fn, order };
    _resizeHandlers.push(handler);
    _resizeHandlers.sort((a, b) => a.order - b.order);
    return () => {
        const i = _resizeHandlers.indexOf(handler);
        if (i >= 0) _resizeHandlers.splice(i, 1);
    };
}
let _resizeRaf = 0;
window.addEventListener('resize', () => {
    if (_resizeRaf) return;
    _resizeRaf = requestAnimationFrame(() => {
        _resizeRaf = 0;
        for (const h of _resizeHandlers) {
            try {
                h.fn();
            } catch (e) {
                console.warn('Resize handler failed:', e && e.message);
            }
        }
    });
});

// ---- Key focus: a small helper two or more files share ------------------------------------------------------
// fitCanvas() removed with the old home page, 2026-11-19; the code is in git before the commit that removed it.
// True when a key press lands in a field the person is typing into, so a one-letter shortcut (M) must not fire.
function isTypingTarget(t) {
    return !!t && (t.tagName === 'INPUT' || t.tagName === 'TEXTAREA' || t.tagName === 'SELECT' || t.isContentEditable);
}

// smooth01() removed with the old home page, 2026-11-19; the code is in git before the commit that removed it.

// ---- Node logos: the registry is each node's own `logo` field in graph-nodes.js ------------------------
// { files: [paths] (several = cycles), light: true (light disc), badge: 'TEXT' (text on the disc instead of the image) }.
// The 3D node disc, the card header chip and the Report header chip all read it from here.
function logoOf(id) {
    const n = GRAPH.nodes.find(x => x.id === id);
    return (n && n.logo) || null;
}

// ---- Group colours: the one rule for colour ------------------------------------------------------------
// A group's colour is written in ONE place: the "color" of its nodes in graph-nodes.js. Nothing else writes a group colour down;
// Whoever needs one asks here, by the group's name, and shades it from there.
function groupColor(group) {
    const n = GRAPH.nodes.find(x => x.group === group);
    return n ? n.color : '#888888';
}
function hexRgb(hex) {
    const m = /^#?([0-9a-f]{6})$/i.exec(hex);
    const v = m ? parseInt(m[1], 16) : 0x888888;
    return [v >> 16, (v >> 8) & 255, v & 255];
}
// mixRgb() and rgbText() removed with the old home page, 2026-11-19; the code is in git before the commit that removed it.

// A repeatable random sequence (mulberry32): the same seed gives the same numbers in [0, 1) on every load, so a layout
// or a baked texture built from it never changes between reloads.
function seededRandom(seed) {
    let s = seed >>> 0;
    return () => {
        s = (s + 0x6d2b79f5) >>> 0;
        let t = s;
        t = Math.imul(t ^ (t >>> 15), t | 1);
        t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
        return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
}
