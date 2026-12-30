// The warnings around her in The City: her globe's red moons (assistant-globe.js khadijahProblems) shown around her small figure,
// City's pill in the top right corner (#pill, her face circle .pf). Each live problem gives her face circle a red ring and a short
// red label hung under the pill's lower edge; her hover title and aria-label name them too. Nothing shows while all is well.
//   NO AI ANSWERING (key: model) - the link is up and no model is known 12 s after it came up, or GET /api/health failed 3 times in a row
//                  (KG_MODEL_MS, KG_HEALTH_FAILS). The model is learned from the socket's hello and response (core-status.js
//                  setBadge / modelKeyOf), and from a CHANGE in /api/health active_model (pollServerModel).
//   MIC          - the microphone was refused, is missing or is muted, or the voice detector cannot be reached (the reasons of her ear,
//                  mic-ear.js), cleared when she listens again or the mic is unmuted. Her mic bridge calls micError(code) / micOk().
//                  The label is the larger one and the whole screen flashes red three times when it appears (mood.js moodFlash).
//   <DEVICE> NN% - one per Bluetooth device at 20 percent or lower (/api/health low_batteries, services/peripherals.py).
// A lost link has no warning around her, as on her own screen (the word OFFLINE says it). /api/health is asked as her globe asks it:
// only while the link is up, 3 s after load and then every 20 s, with an 8 s limit. The page's one socket belongs to the chat
// bridge; this bridge only listens through CityBridge.chat.on. Attach this bridge BEFORE the chat bridge so hello is never missed.
// The City hookup (Builder A, CL-182): the health answer's voice_ready is passed to CityBridge.mic, which shows VOICE NOT READY
// under her state word while her speech server loads (R-SCR-52). The MIC warning is now fed by her own mic (bridge-mic.js).
// The readout's batteries (CL-357, R-RDO-08, R-RDO-09): every connected Bluetooth device with a level (/api/health batteries) is
// one "NAME NN%" entry in #sysB on the top strip, red at 20 percent or lower. Emptied when the link is down, a health request
// fails, the field is missing, and on detach, so an old number never shows. Redrawn only on a change, then the strip's fit
// (CityBridge.cards.fit) is asked again.
// Plain browser script, no modules. Load after City's own script.
(function () {
    'use strict';
    const POLL_MS = 20000; // KG_MODEL_POLL_MS
    const FIRST_POLL_MS = 3000; // KG_FIRST_POLL_MS
    const POLL_TIMEOUT_MS = 8000; // pollServerModel's api() limit
    const MODEL_MS = 12000; // KG_MODEL_MS
    const HEALTH_FAILS = 3; // KG_HEALTH_FAILS
    const TICK_MS = 1000;
    const FLASH_MS = 1500; // MOOD_FLASH_MS: three pulses
    const MIC_FAULTS = new Set(['not-allowed', 'audio-capture', 'voice-detector', 'muted']); // mic-ear.js onFault, and speech-input.js setMicMuted
    const ORDER = ['model', 'mic', 'battery']; // KG_MOON_ORDER
    const MODEL_KEYS = ['haiku', 'sonnet', 'opus', 'gemini', 'chatgpt', 'grok', 'deepseek', 'muse']; // core-status.js MODEL_NAMES, and the four more AIs (llm/openai_style.py)
    const ROW_ID = 'cbHerWarn';
    const FLASH_ID = 'cbHerFlash';
    const WARN_CLASS = 'cb-her-warn';
    const MIC_CLASS = 'cb-her-mic';
    const READOUT_ID = 'sysB';
    const LOW_PERCENT = 20; // services/peripherals.py BATTERY_LOW_PERCENT

    let W = null;
    let attached = false;
    let tickTimer = 0;
    let firstTimer = 0;
    let pollTimer = 0;
    let flashTimer = 0;
    let unsubs = [];
    let subscribedTo = null;
    let upAt = null; // when the link came up; null while it is down
    let fails = 0;
    let model = null; // 'haiku' | 'sonnet' | 'opus' | 'gemini' | null
    let serverModel; // undefined until the first health answer
    let batteries = [];
    let micFault = false;
    let shown = ''; // the labels last drawn
    let hadMic = false;
    let saved = null; // the pill's own title and aria-label
    let drawnB = ''; // the batteries on the readout now, as a key

    const now = () => (W.performance && W.performance.now ? W.performance.now() : Date.now());
    const doc = () => W && W.document;
    const byId = id => (doc() ? doc().getElementById(id) : null);
    const chat = () => (W && W.CityBridge && W.CityBridge.chat) || null;
    const isLive = () => {
        const c = chat();
        try {
            return !!(c && typeof c.isLive === 'function' && c.isLive());
        } catch (e) {
            return false;
        }
    };
    const modelKeyOf = text => {
        const low = String(text || '').toLowerCase();
        // the four more AIs, by a word of their model id or their key (llm/openai_style.py)
        const more = [['gpt', 'chatgpt'], ['grok', 'grok'], ['deepseek', 'deepseek'], ['muse', 'muse']].find(([word]) => low.includes(word));
        return low.includes('haiku') ? 'haiku' : low.includes('sonnet') ? 'sonnet' : low.includes('opus') ? 'opus' : low.includes('gemini') ? 'gemini' : more ? more[1] : null;
    };

    // ---- the problems live now, each { key, label }, in her globe's order
    function problems() {
        const out = [];
        const noModel = model === null && upAt !== null && now() - upAt >= MODEL_MS;
        if (isLive() && (noModel || fails >= HEALTH_FAILS)) out.push({ key: 'model', label: 'NO AI ANSWERING' });
        if (micFault) out.push({ key: 'mic', label: 'MIC' });
        for (const b of batteries) out.push({ key: `battery:${b.name}`, label: `${String(b.name).toUpperCase()} ${b.level}%` });
        const rank = p => ORDER.indexOf(p.key.split(':')[0]);
        return out.sort((a, b) => rank(a) - rank(b) || (a.key < b.key ? -1 : a.key > b.key ? 1 : 0));
    }

    // ---- drawing: the ring (a class on #pill), the labels (one row inside #pill), the title, the flash
    function render() {
        if (!attached) return;
        const pill = byId('pill');
        if (!pill) return;
        const list = problems();
        const text = list.map(p => p.label).join(', ');
        const mic = list.some(p => p.key === 'mic');
        if (mic && !hadMic) flash();
        hadMic = mic;
        pill.classList.toggle(WARN_CLASS, list.length > 0);
        pill.classList.toggle(MIC_CLASS, mic);
        if (text === shown) return;
        shown = text;
        let row = byId(ROW_ID);
        if (!list.length) {
            if (row) row.remove();
            restoreTitle(pill);
            return;
        }
        if (!row) {
            row = doc().createElement('div');
            row.setAttribute('id', ROW_ID);
            row.setAttribute('aria-hidden', 'true'); // the pill's aria-label says it once
            pill.appendChild(row);
        }
        row.textContent = '';
        for (const p of list) {
            const s = doc().createElement('span');
            s.classList.add('w', p.key.split(':')[0]);
            s.textContent = p.label; // device names come from Windows: text only, never markup
            s.setAttribute('title', p.key === 'mic' ? 'The microphone is not available' : p.key === 'model' ? 'No AI is answering' : 'Battery low');
            row.appendChild(s);
        }
        const base = saved && saved.title ? saved.title : 'Khadijah';
        pill.setAttribute('title', `${base}. Warnings ${text}`);
        pill.setAttribute('aria-label', `${base}. Warnings ${text}`);
    }
    function restoreTitle(pill) {
        if (!saved) return;
        if (saved.title === null) pill.removeAttribute('title');
        else pill.setAttribute('title', saved.title);
        if (saved.aria === null) pill.removeAttribute('aria-label');
        else pill.setAttribute('aria-label', saved.aria);
    }
    function flash() {
        const f = byId(FLASH_ID);
        if (!f) return;
        f.classList.remove('on');
        f.classList.add('on');
        if (flashTimer) W.clearTimeout(flashTimer);
        flashTimer = W.setTimeout(() => {
            flashTimer = 0;
            f.classList.remove('on');
        }, FLASH_MS);
    }

    // ---- the readout's batteries (#sysB): one span per device, name in capitals, the level in a b
    function drawReadout(list) {
        const box = byId(READOUT_ID);
        if (!box) {
            drawnB = '';
            return;
        }
        const entries = (Array.isArray(list) ? list : []).filter(b => b && b.name && Number.isFinite(b.level));
        const key = JSON.stringify(entries.map(b => [String(b.name), b.level]));
        if (key === drawnB || (!entries.length && !drawnB)) return;
        drawnB = entries.length ? key : '';
        box.textContent = '';
        for (const b of entries) {
            const s = doc().createElement('span');
            s.setAttribute('title', 'Bluetooth battery');
            s.textContent = String(b.name).toUpperCase(); // device names come from Windows: text only, never markup
            const v = doc().createElement('b');
            v.textContent = `${b.level}%`;
            if (b.level <= LOW_PERCENT) v.classList.add('bad');
            s.appendChild(v);
            box.appendChild(s);
        }
        const cards = W && W.CityBridge && W.CityBridge.cards;
        if (cards && typeof cards.fit === 'function') {
            try {
                cards.fit();
            } catch (e) {
                /* the strip's fit is the cards bridge's business */
            }
        }
    }

    // ---- listening to her socket through the chat bridge
    function subscribe() {
        const c = chat();
        if (!c || typeof c.on !== 'function' || subscribedTo === c) return;
        unsubscribe();
        subscribedTo = c;
        const take = d => {
            const k = d && d.model ? modelKeyOf([d.model, d.effort, d.auto ? 'auto' : ''].filter(Boolean).join(' · ')) : undefined;
            if (k !== undefined) {
                model = k;
                render();
            }
        };
        for (const type of ['hello', 'response']) {
            const off = c.on(type, take);
            if (typeof off === 'function') unsubs.push(off);
        }
    }
    function unsubscribe() {
        for (const off of unsubs) {
            try {
                off();
            } catch (e) {
                /* already gone */
            }
        }
        unsubs = [];
        subscribedTo = null;
    }

    // ---- once a second: the link watch (kgWatchStep), a late chat bridge, the 12-second rule
    function tick() {
        if (!attached) return;
        subscribe();
        if (isLive()) {
            if (upAt === null) upAt = now();
        } else {
            upAt = null;
            fails = 0;
            drawReadout([]); // the link is down: no old number on the readout
        }
        render();
    }

    // ---- /api/health, as pollServerModel asks it
    async function poll() {
        if (!attached || !isLive()) return;
        const mark = W;
        let d;
        let timer = 0;
        try {
            const ctrl = W.AbortController ? new W.AbortController() : null;
            if (ctrl) timer = W.setTimeout(() => ctrl.abort(), POLL_TIMEOUT_MS);
            const res = await W.fetch('/api/health', ctrl ? { signal: ctrl.signal, cache: 'no-store' } : { cache: 'no-store' });
            if (!res || !res.ok) throw new Error('health ' + (res && res.status));
            d = await res.json();
        } catch (e) {
            if (attached && W === mark && isLive()) fails++;
            if (attached && W === mark) drawReadout([]);
            render();
            return;
        } finally {
            if (timer) W.clearTimeout(timer);
        }
        if (!attached || W !== mark) return;
        fails = 0;
        // her speech server not ready: VOICE NOT READY under her state word (assistant-globe.js setVoiceDown; bridge-mic.js shows it)
        if (d && 'voice_ready' in d) {
            const mic = W.CityBridge && W.CityBridge.mic;
            if (mic && typeof mic.setVoiceDown === 'function') mic.setVoiceDown(d.voice_ready === false); // null: no local engine
        }
        drawReadout(d && d.batteries);
        batteries = d && Array.isArray(d.low_batteries) ? d.low_batteries.filter(b => b && b.name && Number.isFinite(b.level)) : [];
        if (d && 'active_model' in d) {
            const m = MODEL_KEYS.includes(d.active_model) ? d.active_model : null;
            if (serverModel !== undefined && m !== serverModel) model = m; // a CHANGE in the server's pick is taken
            else if (serverModel === undefined && model === null && m) model = m; // a model has answered: hello was missed, it is known
            serverModel = m;
        }
        render();
    }

    // ---- the parts City calls from its own mic (NOTES-her.md)
    function micError(code) {
        if (!MIC_FAULTS.has(String(code || ''))) return;
        micFault = true;
        render();
    }
    function micOk() {
        if (!micFault) return;
        micFault = false;
        render();
    }

    function attach(page) {
        if (attached) detach();
        W = page;
        if (!W || !W.document) return;
        attached = true;
        upAt = null;
        fails = 0;
        model = null;
        serverModel = undefined;
        batteries = [];
        micFault = false;
        shown = '';
        hadMic = false;
        drawnB = '';
        const box = byId(READOUT_ID);
        if (box) box.textContent = '';
        const pill = byId('pill');
        saved = pill ? { title: pill.getAttribute('title'), aria: pill.getAttribute('aria-label') } : null;
        const body = W.document.body;
        if (body && !byId(FLASH_ID)) {
            const f = W.document.createElement('div');
            f.setAttribute('id', FLASH_ID);
            f.setAttribute('aria-hidden', 'true');
            body.appendChild(f);
        }
        subscribe();
        tick();
        tickTimer = W.setInterval(tick, TICK_MS);
        firstTimer = W.setTimeout(() => {
            firstTimer = 0;
            poll();
            pollTimer = W.setInterval(poll, POLL_MS);
        }, FIRST_POLL_MS);
    }

    function detach() {
        if (!W) return;
        attached = false;
        for (const t of [tickTimer, pollTimer]) if (t) W.clearInterval(t);
        for (const t of [firstTimer, flashTimer]) if (t) W.clearTimeout(t);
        tickTimer = pollTimer = firstTimer = flashTimer = 0;
        unsubscribe();
        const pill = byId('pill');
        if (pill) {
            pill.classList.remove(WARN_CLASS, MIC_CLASS);
            restoreTitle(pill);
        }
        for (const id of [ROW_ID, FLASH_ID]) {
            const e = byId(id);
            if (e) e.remove();
        }
        drawReadout([]);
        saved = null;
        shown = '';
        hadMic = false;
        micFault = false;
        batteries = [];
    }

    window.CityBridge = window.CityBridge || {};
    window.CityBridge.her = { attach, detach, micError, micOk, problems: () => (attached ? problems() : []) };
})();
