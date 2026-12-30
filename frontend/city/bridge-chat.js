// The City's typing bar, suggestion chips, mic text, reply line, name and model badge, driven by her real chat path.
// Typed text goes to her exactly as her own bar sends it (control-bar.js -> ws-client.js sendUserText: {text, id} on /ws, a
// {type:'cancel'} first when a reply is still in flight, "stop khadijah" / "restart khadijah" caught and posted to /api/kill or
// /api/restart). Her answers come back as the same messages ws-client.js handles (hello, response, audio, done, error,
// open_node, open_section) and land in City's own reply() line, pill and title. announce(node) says a node's name when her
// shOpenNode opens its card (integration, 2026-11-15).
// The hook is one line the integrator adds at the top of City's route() (NOTES-chat.md): City's bar submit, chip clicks and the
// mic's final result all call route(), and route() hands the words to CityBridge.chat.route(raw) first. While attached the
// bridge takes every line, so City's sample replies never run; with her server down it says what her own page says ("Not
// connected to the server.") and retries the socket quietly. Opened from file:// it does not attach, so the prototype still works.
// Her server allows ONE live socket per browser (routes/ws.py: a newer page evicts the older, close code 4000), so this bridge
// owns the page's only socket; other bridges use CityBridge.chat.on(type, fn) and CityBridge.chat.send(obj).
// The City hookup (Builder A, CL-182): her voice is played by her own audio-player.js through CityBridge.mic (bridge-mic.js) once her
// files are loaded, so her mic hears around her voice exactly as on her old screen; this bridge's own cut-down player is the
// fallback. City's speaker (#voice) starts on and remembers the choice (R-SCR-53); Escape stops her reply (R-SCR-54, speech-input.js
// does it once loaded); a card her server opens by voice does not cancel her spoken answer (R-SCR-55).
// The join (CL-182, 2026-11-15): narrate(text) says the frame bridge's lines (narration, update notice, robot check) through the same
// player as her replies, and quietLine(id) tells the frame that a card's "<name> activated." or a narrated line is not a reply, so
// its end flashes no gold light (ws-client.js quietReplyIds).
// Plain browser script, no modules. Load after City's own script.
(function () {
    'use strict';
    const RETRY_MIN_MS = 1000;
    const RETRY_MAX_MS = 15000;
    const REPLACED_CLOSE_CODE = 4000;
    const PAUSED_MESSAGE = 'This assistant is open in another tab, so this one is paused. You can close it.'; // ws-client.js
    const NOT_CONNECTED = 'Not connected to the server.'; // ws-client.js sendUserText
    const LIVE_CLASS = 'cb-chat'; // on <body> while her socket is open; City's CSS hides the pill's Sample mark with it (NOTES-chat.md)
    const WAIT_CLASS = 'cb-wait'; // on <body> while attached but not connected; City's CSS shows OFFLINE and "Not connected" on her pill
    function linkShown(open) {
        const body = W && W.document && W.document.body;
        if (!body || !body.classList) return;
        body.classList[open ? 'add' : 'remove'](LIVE_CLASS);
        body.classList[open ? 'remove' : 'add'](WAIT_CLASS);
    }
    const MODEL_SHOWN = { haiku: 'Haiku', sonnet: 'Sonnet', opus: 'Opus', gemini: 'Gemini Flash', chatgpt: 'ChatGPT', grok: 'Grok', deepseek: 'DeepSeek', muse: 'Muse' }; // City writes the family in title case
    const SPEAKER_KEY = 'city-speaker'; // 'on' or 'off', his last choice on City's speaker button (R-SCR-53)
    const VOICE_OPEN_MS = 15000; // a card her server opens by voice may say its name this long after; that line never cuts her answer

    // When this page was opened, in whole milliseconds. Every connect tells her server, so an older tab that reconnects after a
    // restart never pushes out a newer one (R-MIC-15). A page that reloads itself (bridge-frame.js) is still the page it was: it
    // keeps its time across that one reload, "<opened> <when it was kept>". F5 makes a new page.
    const OPENED_KEY = 'cityPageOpened';
    const OPENED_KEPT_MS = 30000; // a reload takes seconds, also from a server that is still starting; later than this it was not that reload
    function readOpened() {
        try {
            const kept = /^([0-9]{1,15}) ([0-9]{1,15})$/.exec(window.sessionStorage.getItem(OPENED_KEY));
            window.sessionStorage.removeItem(OPENED_KEY);
            if (kept && Math.abs(Date.now() - Number(kept[2])) <= OPENED_KEPT_MS) return Number(kept[1]);
        } catch (e) {
            /* storage blocked: a new page */
        }
        return Math.round((typeof performance !== 'undefined' && performance.timeOrigin) || Date.now());
    }
    const opened = readOpened();
    function keepOpened() {
        try {
            window.sessionStorage.setItem(OPENED_KEY, `${opened} ${Date.now()}`);
        } catch (e) {
            /* storage blocked: after the reload it counts as a new page */
        }
    }

    let W = null; // City's window
    let ws = null;
    let attached = false;
    let evicted = false;
    let retryMs = RETRY_MIN_MS;
    let retryTimer = 0;
    let replyCounter = 0;
    let activeId = null;
    let name = '';
    let saved = null; // what attach changed, put back by detach
    let voiceOpen = null; // { id, until }: the node her server just opened by voice
    let keyHandler = null;
    let speakerHandler = null;
    const subs = {}; // type -> [fn]
    // The ids of spoken lines that follow a click or a notice (a card's "<name> activated.", her narration) and whose "done" has not
    // come yet: not replies, so their end flashes no gold light (ws-client.js quietReplyIds). Narrated lines are not written in her
    // reply line either (her own page wrote none).
    const quietIds = new Set();
    const narrateIds = new Set();
    // her mic and voice player (bridge-mic.js) once her own files are loaded; null before, or without the mic bridge
    const herVoice = () => {
        const m = W && W.CityBridge && W.CityBridge.mic;
        try {
            return m && typeof m.voiceReady === 'function' && m.voiceReady() ? m : null;
        } catch (e) {
            return null;
        }
    };
    // her state: through her own setOrbState (the mic bridge's seam, so her mic knows it too) when it is there, else City's setState
    const setHer = s => (W && typeof W.setOrbState === 'function' ? call('setOrbState', s) : call('setState', s));

    // City's const globals (GRAPH, VIEWS, TOOLS) are script-scope lexicals, not window properties: read them by bare name.
    const lex = {
        graph: () => (typeof GRAPH !== 'undefined' ? GRAPH : W && W.GRAPH) || null,
        views: () => (typeof VIEWS !== 'undefined' ? VIEWS : W && W.VIEWS) || [],
        tools: () => (typeof TOOLS !== 'undefined' ? TOOLS : W && W.TOOLS) || {},
        shSections: () => (typeof SH_SECTIONS !== 'undefined' ? SH_SECTIONS : W && W.SH_SECTIONS) || null
    };
    const q = s => (W && W.document ? W.document.querySelector(s) : null);
    const byId = id => (W && W.document ? W.document.getElementById(id) : null);
    const call = (fn, ...a) => {
        try {
            return W && typeof W[fn] === 'function' ? W[fn](...a) : undefined;
        } catch (e) {
            return undefined;
        }
    };
    const live = () => !!ws && ws.readyState === W.WebSocket.OPEN && !evicted;

    function send(obj) {
        if (!live()) return false;
        try {
            ws.send(JSON.stringify(obj));
            return true;
        } catch (e) {
            return false;
        }
    }

    function on(type, fn) {
        (subs[type] = subs[type] || []).push(fn);
        return () => {
            subs[type] = (subs[type] || []).filter(f => f !== fn);
        };
    }

    // ---- what City shows of her
    function modelShown(model) {
        const low = String(model || '').toLowerCase();
        // the four more AIs, by a word of their model id or their key (llm/openai_style.py)
        const more = [['gpt', 'chatgpt'], ['grok', 'grok'], ['deepseek', 'deepseek'], ['muse', 'muse']].find(([word]) => low.includes(word));
        const key = low.includes('haiku') ? 'haiku' : low.includes('sonnet') ? 'sonnet' : low.includes('opus') ? 'opus' : low.includes('gemini') ? 'gemini' : more ? more[1] : null;
        return key ? MODEL_SHOWN[key] : String(model || '').split(' · ')[0];
    }
    function setBadge(model) {
        const m = byId('pillModel');
        if (m && model) m.textContent = modelShown(model);
    }
    function setName(n) {
        if (!n) return;
        name = String(n);
        const set = (sel, text) => {
            const e = q(sel);
            if (e) e.textContent = text;
        };
        set('#brand', name);
        set('#pill .pn', name.toUpperCase());
        set('#title .k', name);
        for (const sel of ['#planet', '#pill']) {
            const e = q(sel);
            if (e) e.title = name;
        }
    }
    function voiceOn() {
        const v = q('#voice');
        return !!(v && v.classList && v.classList.contains('on'));
    }
    // City's speaker button: its look and words, and City's own speakOn (app.js), all set to `on`
    function speakerShow(on) {
        try {
            speakOn = on; // City's own flag (app.js), so its click handler flips from here
        } catch (e) {
            /* not City's page */
        }
        const v = q('#voice');
        if (v) {
            if (v.classList && typeof v.classList.toggle === 'function') v.classList.toggle('on', on);
            v.title = 'Spoken replies: ' + (on ? 'on' : 'off');
            if (typeof v.setAttribute === 'function') v.setAttribute('aria-label', 'Spoken replies ' + (on ? 'on' : 'off'));
        }
        const vw = byId('vw');
        if (vw && typeof vw.setAttribute === 'function') vw.setAttribute('opacity', on ? '1' : '.35');
    }
    function speakerRemembered() {
        try {
            return W.localStorage.getItem(SPEAKER_KEY) !== 'off'; // on unless he turned it off (her guide: she always speaks)
        } catch (e) {
            return true;
        }
    }
    function speakerClicked() {
        const on = voiceOn(); // City's own click handler has just flipped it
        speakerShow(on);
        try {
            W.localStorage.setItem(SPEAKER_KEY, on ? 'on' : 'off');
        } catch (e) {
            /* no storage: the choice lasts this page only */
        }
        if (!on) {
            const m = herVoice();
            if (m) m.stopVoice();
            else if (playing) {
                clearAudio();
                setHer('idle');
            }
        }
    }
    function showLine(text) {
        if (!text) return;
        call('reply', String(text));
        if (name) {
            const small = q('#reply small');
            if (small) small.textContent = name;
        }
        // With City's speaker on, her real voice plays (queueAudio); City's reply() skips the browser voice while isLive() (NOTES).
    }

    // ---- her voice (audio-player.js, cut down: base64 pieces decoded and played in order)
    let audioCtx = null;
    let queue = [];
    let playing = false;
    let moreExpected = false;
    let playGen = 0;
    let source = null;
    function ctx() {
        if (!audioCtx) {
            const AC = W.AudioContext || W.webkitAudioContext;
            if (!AC) return null;
            audioCtx = new AC();
        }
        if (audioCtx.resume) audioCtx.resume().catch(() => {});
        return audioCtx;
    }
    function clearAudio() {
        const m = herVoice();
        if (m) m.clear(); // her own player (audio-player.js clearAudio) and the half-heard speech
        playGen++;
        queue = [];
        playing = false;
        moreExpected = false;
        if (source) {
            try {
                source.stop();
            } catch (e) {
                /* already ended */
            }
        }
        source = null;
    }
    function queueAudio(data) {
        const m = herVoice();
        if (m) {
            m.audio(data, voiceOn()); // her own audio-player.js plays it, so her mic stays quiet while she talks
            return;
        }
        moreExpected = !!data.more;
        if (!data.audio || !voiceOn()) return;
        queue.push(data.audio);
        if (!playing) playNext();
    }
    function playNext() {
        if (!queue.length) {
            playing = false;
            source = null;
            if (!moreExpected) setHer('idle');
            return;
        }
        const c = ctx();
        if (!c) {
            queue = [];
            return;
        }
        playing = true;
        const b64 = queue.shift();
        let bytes;
        try {
            const bin = W.atob(b64);
            bytes = new Uint8Array(bin.length);
            for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
        } catch (e) {
            playNext();
            return;
        }
        const gen = playGen;
        c.decodeAudioData(bytes.buffer)
            .then(buffer => {
                if (gen !== playGen) return;
                const s = c.createBufferSource();
                s.buffer = buffer;
                s.connect(c.destination);
                source = s;
                s.onended = () => {
                    if (gen === playGen) playNext();
                };
                setHer('speaking'); // only as her voice really starts (R-SCR-49)
                s.start(0);
            })
            .catch(() => {
                if (gen === playGen) playNext();
            });
    }

    // ---- sending, the way her bar does
    function cancelReply() {
        if (activeId !== null) send({ type: 'cancel', id: activeId });
        activeId = null;
        clearAudio();
    }
    // Called by City's route(raw). Returns true when the bridge took the line (always, while attached), false to let City run.
    function routeToHer(raw) {
        if (!attached) return false;
        const text = String(raw == null ? '' : raw).trim();
        if (!text) return true;
        if (!live()) {
            showLine(evicted ? PAUSED_MESSAGE : NOT_CONNECTED);
            setHer('idle');
            return true;
        }
        const phrase = text.toLowerCase().replace(/[\s.!?]+/g, ' ').trim();
        // the package: the phrase says the name the person gave her (CITY_TEMPLATE.assistant), normalised as above
        const herName = String((W && (W.CITY_TEMPLATE || W.CITY_SETUP || {}).assistant) || '').toLowerCase().replace(/[\s.!?]+/g, ' ').trim() || 'khadijah';
        if (phrase === 'stop ' + herName || phrase === 'restart ' + herName) {
            try {
                Promise.resolve(W.fetch(phrase === 'stop ' + herName ? '/api/kill' : '/api/restart', { method: 'POST' })).catch(() => {});
            } catch (e) {
                /* the server may drop the connection while it stops */
            }
            return true;
        }
        cancelReply();
        setHer('thinking');
        call('flReplyStart'); // her live face (face-live.js): the server is told again what this page wants
        activeId = ++replyCounter;
        if (!send({ text, id: activeId })) {
            activeId = null;
            showLine(NOT_CONNECTED);
            setHer('idle');
        }
        return true;
    }

    // Her shOpenNode has her say the node's name (ws-client.js announceNode); bridge-menu.js's announceNode passes it here.
    // Same frame as hers: a reply in flight is cancelled first, then {type:'announce', id, nodeId}. false when not connected.
    // A card her server opened by voice (open_node) is her answer's own doing: its name is not said over her answer (R-SCR-55;
    // her own page opened it with openNode alone, ws-client.js open_node, and never announced it).
    function announce(n) {
        if (!attached || !live() || !n || !n.id) return false;
        if (voiceOpen && voiceOpen.id === n.id && Date.now() < voiceOpen.until) {
            voiceOpen = null;
            return true;
        }
        cancelReply();
        activeId = ++replyCounter;
        quietIds.add(activeId);
        if (!send({ type: 'announce', id: activeId, nodeId: n.id })) {
            quietIds.delete(activeId);
            activeId = null;
            return false;
        }
        return true;
    }

    // A line she says with no model call (shell-narrate.js: {type:'narrate', id, text}, routes/ws.py "narrate"), for the frame
    // bridge's narration, update notice and robot check. It plays as her replies do, through her own player (CityBridge.mic), so
    // there is one player on the page. Never over a reply in flight: false then, or when not connected.
    function narrate(text) {
        const t = String(text == null ? '' : text).trim();
        if (!attached || !live() || !t || activeId !== null) return false;
        activeId = ++replyCounter;
        quietIds.add(activeId);
        narrateIds.add(activeId);
        if (!send({ type: 'narrate', id: activeId, text: t })) {
            quietIds.delete(activeId);
            narrateIds.delete(activeId);
            activeId = null;
            return false;
        }
        return true;
    }

    // ---- what she is told on connect: the nodes and sections City draws (her spoken "open <x>" matches against these)
    function pageSections() {
        const sh = lex.shSections();
        if (sh) return sh.map(s => ({ id: s.id, label: s.label }));
        return [{ id: 'home', label: 'Home' }]
            .concat(lex.views().map(v => ({ id: v.id, label: v.group || v.label || v.id })))
            .concat([
                { id: 'calendar', label: 'Calendar' },
                { id: 'tasks', label: 'Tasks' },
                { id: 'whatsapp', label: 'WhatsApp' }
            ]);
    }
    function sendPageNodes() {
        const g = lex.graph();
        send({
            type: 'nodes',
            nodes: g && g.nodes ? g.nodes.map(n => ({ id: n.id, label: n.label, voice: !(n.type === 'link' && call('linkOpens', n.url) === false) })) : [],
            sections: pageSections()
        });
    }

    // ---- what she sends
    // Another tab took her: her mic goes off first (while this page may still switch it), as her pausePage did.
    function pauseMic() {
        const m = W && W.CityBridge && W.CityBridge.mic;
        try {
            if (m && typeof m.pause === 'function') m.pause();
            else W.speechSynthesis.cancel(); // no mic bridge to cut the browser's own voice off
        } catch (e) {
            /* a browser with no voice of its own */
        }
    }
    const HANDLERS = {
        replaced: () => {
            pauseMic();
            evicted = true; // another tab took her one live socket; the close (4000) follows
        },
        hello: d => {
            setName(d.name);
            setBadge(d.model);
        },
        model: d => setBadge(d.model), // a picked or used model timed out: the badge goes back with no reply (R-MOD-04)
        response: d => {
            if (d.id !== activeId) return;
            if (d.model) setBadge(d.model);
            if (!narrateIds.has(d.id)) showLine(d.text);
            const m = herVoice();
            if (m) m.response(d, voiceOn()); // VOICE NOT READY, her live face, her voice (ws-client.js response)
            else queueAudio(d);
        },
        audio: d => {
            if (d.id === activeId) queueAudio(d);
        },
        done: d => {
            quietIds.delete(d.id); // the subscribers (the frame's gold light) have already asked quietLine(id)
            narrateIds.delete(d.id);
            if (d.id !== activeId) return;
            activeId = null;
            moreExpected = false;
            const m = herVoice();
            if (m) m.done(); // her state and the mic come back now, or when her voice ends (ws-client.js done)
            else if (!playing && !queue.length) setHer('idle');
        },
        error: d => {
            quietIds.delete(d.id);
            narrateIds.delete(d.id);
            if (d.id !== activeId) return;
            activeId = null;
            const m = herVoice();
            if (m) m.error();
            else clearAudio();
            showLine(d.text || 'That reply failed.');
            if (!m) setHer('idle');
        },
        open_node: d => {
            const g = lex.graph();
            // City's node opener takes the id; it is cityOpenNode in the integrated page (her cards.js owns the name openNode)
            if (g && g.nodes && g.nodes.some(n => n.id === d.id)) call('cityOpenNode', d.id);
        },
        open_section: d => {
            const tools = lex.tools();
            if (d.id === 'home') call('goHome');
            else if (typeof tools[d.id] === 'function') tools[d.id]();
            else if (lex.views().some(v => v.id === d.id)) call('openSection', d.id);
        }
    };
    const REPLACEABLE = new Set(['open_node', 'open_section']); // a subscriber takes these over from City's default

    function dispatch(d) {
        if (d.type === 'open_node' && d.id) voiceOpen = { id: d.id, until: Date.now() + VOICE_OPEN_MS };
        const list = subs[d.type] || [];
        for (const fn of list) {
            try {
                fn(d);
            } catch (e) {
                /* one bridge's error never stops the others */
            }
        }
        if (list.length && REPLACEABLE.has(d.type)) return;
        const h = HANDLERS[d.type];
        if (h) {
            try {
                h(d);
            } catch (e) {
                /* a bad message never breaks the page */
            }
        }
    }

    // ---- the socket
    function connect() {
        retryTimer = 0;
        if (!attached || evicted) return;
        const proto = W.location.protocol;
        let sock;
        try {
            sock = new W.WebSocket(`${proto === 'https:' ? 'wss' : 'ws'}://${W.location.host}/ws?opened=${opened}`);
        } catch (e) {
            scheduleRetry();
            return;
        }
        ws = sock;
        sock.onopen = () => {
            if (sock !== ws) return;
            retryMs = RETRY_MIN_MS;
            activeId = null;
            clearAudio();
            linkShown(true);
            sendPageNodes();
        };
        sock.onmessage = ev => {
            if (sock !== ws) return;
            let d;
            try {
                d = JSON.parse(ev.data);
            } catch (e) {
                return;
            }
            if (d && typeof d.type === 'string') dispatch(d);
        };
        sock.onerror = () => {
            /* onclose follows */
        };
        sock.onclose = ev => {
            if (sock !== ws) return;
            ws = null;
            activeId = null;
            clearAudio();
            if (ev && ev.code === REPLACED_CLOSE_CODE) {
                pauseMic();
                evicted = true; // another tab has her: never fight it for the socket
            }
            if (!attached) return;
            linkShown(false);
            if (evicted) return;
            scheduleRetry();
        };
    }
    function scheduleRetry() {
        if (!attached || evicted || retryTimer) return;
        const delay = retryMs + Math.floor(Math.random() * 500);
        retryMs = Math.min(RETRY_MAX_MS, retryMs * 2);
        retryTimer = W.setTimeout(connect, delay);
    }

    function attach(page) {
        if (attached) detach();
        W = page;
        attached = true;
        evicted = false;
        retryMs = RETRY_MIN_MS;
        const proto = W.location && W.location.protocol;
        if (proto !== 'http:' && proto !== 'https:') {
            attached = false; // file:// has Origin null, which her server refuses: City stays the prototype
            return;
        }
        const keep = sel => {
            const e = q(sel);
            return e ? e.textContent : null;
        };
        saved = { brand: keep('#brand'), pn: keep('#pill .pn'), titleK: keep('#title .k'), model: byId('pillModel') ? byId('pillModel').textContent : null };
        // City's speaker starts on (her voice speaks every reply) unless he turned it off last time (R-SCR-53)
        speakerShow(speakerRemembered());
        const v = q('#voice');
        if (v && typeof v.addEventListener === 'function') {
            speakerHandler = speakerClicked;
            v.addEventListener('click', speakerHandler); // after City's own handler, which flips it
        }
        // Escape stops her reply (R-SCR-54): her speech-input.js does it once her files are loaded; until then, this
        if (W.document && typeof W.document.addEventListener === 'function') {
            keyHandler = e => {
                if (e.key !== 'Escape' || herVoice()) return;
                if (activeId !== null || playing || queue.length) {
                    cancelReply();
                    setHer('idle');
                }
            };
            W.document.addEventListener('keydown', keyHandler);
        }
        linkShown(false); // OFFLINE until her socket opens
        connect();
    }

    function detach() {
        if (!W) return;
        attached = false;
        if (retryTimer) W.clearTimeout(retryTimer);
        retryTimer = 0;
        const sock = ws;
        ws = null;
        if (sock) {
            try {
                sock.close();
            } catch (e) {
                /* already closed */
            }
        }
        activeId = null;
        clearAudio();
        const v = q('#voice');
        if (v && speakerHandler && typeof v.removeEventListener === 'function') v.removeEventListener('click', speakerHandler);
        speakerHandler = null;
        if (keyHandler && W.document && typeof W.document.removeEventListener === 'function') W.document.removeEventListener('keydown', keyHandler);
        keyHandler = null;
        voiceOpen = null;
        const body = W.document && W.document.body;
        if (body && body.classList) {
            body.classList.remove(LIVE_CLASS);
            body.classList.remove(WAIT_CLASS);
        }
        if (saved) {
            const put = (sel, v) => {
                const e = q(sel);
                if (e && v != null) e.textContent = v;
            };
            put('#brand', saved.brand);
            put('#pill .pn', saved.pn);
            put('#title .k', saved.titleK);
            const m = byId('pillModel');
            if (m && saved.model != null) m.textContent = saved.model;
        }
        saved = null;
        name = '';
    }

    window.CityBridge = window.CityBridge || {};
    window.CityBridge.chat = {
        attach,
        detach,
        route: routeToHer,
        send,
        on,
        announce,
        narrate,
        // true while `id` is a spoken line that is not a reply (a card's "<name> activated.", her narration): its end flashes no light
        quietLine: id => quietIds.has(id),
        isLive: () => attached && live(),
        // for her mic and voice (bridge-mic.js): the reply in flight, whether another tab has her, and her Escape's cancel
        activeId: () => activeId,
        paused: () => attached && evicted,
        cancel: cancelReply,
        // for bridge-frame.js, just before it reloads the page
        keepOpened
    };
})();
