// The City hookup: start, stop and the screen's signals (Builder B). Purpose: The City's edge glow, event line, two lights, STOP
// KHADIJAH and RESTART with their confirm boxes, the start-up wait, the restart dim-and-close and self reload, the second-tab pause,
// narration, her update notice, the robot-check prompt and spelling in the two text boxes (hookup plan items 9-11 and 13-21,
// R-SCR-57 to R-SCR-68; the joins sheet fixes the names and places). Owner: the owner, designed and directed by the owner, built with Claude.
// Version 1.2.0, 2026-11-16 (1.2.0, 2026-11-16, comments only: the event line sits at the lower left under the menu, and the
// narrate switch on its top row at the right, as placeNarrate does; 1.1.0, 2026-11-15, the join: narration plays through the
// chat bridge's narrate and her own player, no second player here; a card's "<name> activated." flashes no gold; WhatsApp's and
// the report's signals moved to the bridges where they land. 1.0.0: CL-182).
//
// Her own code is the source of every behavior and every word here: control-bar.js (the boxes, the stop and the restart),
// startup.js (/api/ready, 700 ms polls, shown at once with reduced motion), ws-client.js (bootCheck, pausePage, PAUSED_MESSAGE),
// core-status.js (the gold flash and the listening light), mood.js (calm, alert after 2.5 s of a lost link, 6 s for a failed reply,
// the sweep), shell-engine.js (the event lines), shell-narrate.js (narration, the update notice, the
// robot check) and spell-suggest.js (loaded as it is and pointed at City's two boxes).
//
// CityBridge.frame: event(text), glow(kind), light(kind) and state() may be called at any time, before attach too: what they are
// told is kept and drawn when the frame attaches; with the bridges off nothing is drawn. whenReady(fn) is the title's wait (app.js).
// The page's one socket is bridge-chat.js's: this file only listens (CityBridge.chat.on) and sends (CityBridge.chat.send).
'use strict';
window.CityBridge = window.CityBridge || {};
(function () {
    // ---- her words
    const PAUSED_MESSAGE = 'This assistant is open in another tab, so this one is paused. You can close it.'; // ws-client.js
    // the package: the buttons and their boxes say the name the person gave the assistant (CITY_TEMPLATE.assistant, made safe
    // the way template.js makes it; "Assistant" when none was given), and her own words when the page has no template
    const HER_TPL = window.CITY_TEMPLATE && typeof window.CITY_TEMPLATE === 'object' ? window.CITY_TEMPLATE : null;
    const HER_NAME = HER_TPL
        ? String(HER_TPL.assistant == null ? '' : HER_TPL.assistant).replace(/&/g, ' and ').replace(/[<>"`]/g, '').replace(/\s+/g, ' ').trim().slice(0, 40) || 'Assistant'
        : String((window.CITY_SETUP || {}).assistant || '').replace(/&/g, ' and ').replace(/[<>"`]/g, '').replace(/\s+/g, ' ').trim().slice(0, 40) || 'Khadijah'; // his own install: CITY_SETUP
    const HER_NAME_UP = HER_NAME.toUpperCase();
    const STOP_TITLE = 'STOP ' + HER_NAME_UP + '?'; // control-bar.js
    const STOP_TEXT = 'This stops ' + HER_NAME + ', the link to WhatsApp and the browser that reads web pages in the background, and closes the window of the server.';
    const RESTART_TITLE = 'RESTART ' + HER_NAME_UP + '?';
    const RESTART_TEXT = 'This stops ' + HER_NAME + ' exactly as STOP ' + HER_NAME_UP + ' does, then starts ' + (HER_TPL ? 'it' : 'her') +
        ' again a few seconds later in a new window.';
    // ---- her timings
    const READY_POLL_MS = 700; // startup.js BOOT_POLL_MS
    const READY_MAX_FAILS = 3; // startup.js BOOT_MAX_FAILS
    const OFFLINE_ALERT_MS = 2500; // mood.js MOOD_OFFLINE_MS: a page load or a blip is not a failure
    const FAIL_ALERT_MS = 6000; // mood.js MOOD_ALERT_MS
    const SWEEP_MS = 1600; // mood.js MOOD_SWEEP_MS
    const WA_PULSE_MS = 5500; // style.css sh-glow-pulse: 1.1 s, five times
    const GOLD_MS = 2400; // style.css sh-flash: 0.6 s, four times
    const BOOT_FIRST_MS = 3000; // main.js bootCheck(3000)
    const BOOT_AGAIN_MS = 1500; // ws-client.js bootCheck(1500) on a reconnect
    const NARRATE_WAIT_MS = 700; // shell-narrate.js
    const NARRATE_GAP_MS = 4000;
    const PATCH_RETRY_MS = 15000;
    const PATCH_TRIES = 40;
    const NEEDYOU_RETRY_MS = 5000;
    const NEEDYOU_TRIES = 12;
    const NARRATE_KEY = 'sh-narrate'; // her key: the choice carries over from her old page
    const BOOT_KEY = 'khadijahBootId'; // ws-client.js
    const MAX_LINES = 4;
    const SAME_LINE_MS = 2000; // the same line twice this close (two bridges reporting one thing) is shown once

    let W = null;
    let attached = false;
    let paused = false;
    let stopping = false;
    const S = { lines: [], base: 'micoff', held: null, temp: null, listening: false };
    let lastLine = { text: '', t: 0 };

    const D = () => (W && W.document) || document;
    const byId = id => D().getElementById(id);
    const chat = () => (window.CityBridge && window.CityBridge.chat) || null;
    const live = () => {
        const c = chat();
        return !!(c && typeof c.isLive === 'function' && c.isLive());
    };
    const send = frame => {
        const c = chat();
        return !!(c && typeof c.send === 'function' && c.send(frame));
    };
    const reduced = () => {
        try {
            return window.matchMedia('(prefers-reduced-motion: reduce)').matches;
        } catch (e) {
            return false;
        }
    };
    const pad2 = n => (n < 10 ? '0' : '') + n;
    // the package: the clock chosen at setup (window.CITY_TEMPLATE.hour24 false: 12-hour with AM or PM);
    // otherwise military time, midnight 0000
    const clock = d => ((window.CITY_TEMPLATE || window.CITY_SETUP || {}).hour24 === false
        ? ((d.getHours() % 12) || 12) + ':' + pad2(d.getMinutes()) + (d.getHours() < 12 ? ' AM' : ' PM')
        : pad2(d.getHours()) + pad2(d.getMinutes()));
    const el = (tag, attrs, text) => {
        const e = D().createElement(tag);
        for (const k of Object.keys(attrs || {})) e.setAttribute(k, attrs[k]);
        if (text != null) e.textContent = text;
        return e;
    };
    const restartAnim = (e, cls) => {
        e.classList.remove(cls);
        void e.offsetWidth; // the animation starts again from its beginning
        e.classList.add(cls);
    };

    // ================================================================ the event line (R-SCR-63)
    function event(text, whole) { // whole: this line wraps, nothing of it is cut off
        const t = String(text == null ? '' : text)
            .replace(/\s+/g, ' ')
            .trim();
        if (!t) return;
        const now = Date.now();
        if (t === lastLine.text && now - lastLine.t < SAME_LINE_MS) return;
        lastLine = { text: t, t: now };
        S.lines.unshift({ hhmm: clock(new Date()), text: t, whole: whole === true });
        if (S.lines.length > MAX_LINES) S.lines.length = MAX_LINES;
        drawLines();
    }
    function drawLines() {
        const box = attached && byId('events');
        if (!box) return;
        box.textContent = '';
        for (const l of S.lines) {
            const row = el('div', { class: l.whole ? 'cbfLine cbfWhole' : 'cbfLine' });
            row.appendChild(el('span', { class: 'cbfT' }, l.hhmm));
            row.appendChild(D().createTextNode(' '));
            row.appendChild(el('span', { class: 'cbfX' }, l.text));
            box.appendChild(row);
        }
        box.classList.toggle('cbfEmpty', !S.lines.length);
    }

    // ================================================================ the edge glow (R-SCR-62)
    // base: calm or micoff (the mic's own state). held: alert, until calm or micoff is set again. temp: whatsapp or wake, for one run.
    let tempTimer = 0;
    let failTimer = 0;
    function glowNow() {
        return S.temp || S.held || S.base;
    }
    function glow(kind) {
        if (kind === 'calm' || kind === 'micoff') {
            const woke = kind === 'calm' && S.base === 'micoff';
            S.base = kind;
            S.held = null;
            clearTimeout(failTimer);
            if (woke) runTemp('wake', SWEEP_MS);
        } else if (kind === 'alert') {
            S.held = 'alert';
        } else if (kind === 'whatsapp') {
            runTemp('whatsapp', WA_PULSE_MS);
        } else if (kind === 'wake') {
            runTemp('wake', SWEEP_MS);
        } else return;
        drawGlow();
    }
    function runTemp(kind, ms) {
        clearTimeout(tempTimer);
        S.temp = kind;
        const g = attached && byId('edgeGlow');
        if (g && !reduced()) restartAnim(g.querySelector(kind === 'wake' ? '.cbfSweep' : '.cbfWa'), 'go');
        tempTimer = setTimeout(
            () => {
                S.temp = null;
                const e = attached && byId('edgeGlow');
                if (e) e.querySelectorAll('.go').forEach(x => x.classList.remove('go'));
                drawGlow();
            },
            reduced() ? 600 : ms
        );
    }
    function drawGlow() {
        const g = attached && byId('edgeGlow');
        if (!g) return;
        const k = S.held || S.base; // what the edge itself wears; the pulse and the sweep are their own layers
        g.dataset.glow = glowNow();
        g.classList.toggle('calm', k === 'calm');
        g.classList.toggle('micoff', k === 'micoff');
        g.classList.toggle('alert', k === 'alert');
    }
    // a failed reply: red for a few seconds, then back (mood.js moodAlert)
    function failAlert() {
        glow('alert');
        clearTimeout(failTimer);
        failTimer = setTimeout(() => {
            if (S.held === 'alert' && (live() || !wasLive)) {
                S.held = null;
                drawGlow();
            }
        }, FAIL_ALERT_MS);
    }

    // ================================================================ the two lights (R-SCR-64)
    function light(kind) {
        if (kind === 'gold') {
            const g = attached && byId('lightGold');
            if (g && !reduced()) {
                restartAnim(g, 'flash'); // core-status.js ringBell(): no flash with reduced motion
                clearTimeout(light.t);
                light.t = setTimeout(() => g.classList.remove('flash'), GOLD_MS + 100);
            }
        } else if (kind === 'listen-on' || kind === 'listen-off') {
            S.listening = kind === 'listen-on';
            drawListen();
        }
    }
    function drawListen() {
        const e = attached && byId('lightListen');
        if (!e) return;
        e.classList.toggle('on', S.listening);
        e.setAttribute('aria-label', S.listening ? 'Listening' : 'Not listening'); // core-status.js EAR_LABELS
        e.title = S.listening ? 'Listening' : 'Not listening';
    }

    function state() {
        return { events: S.lines.map(l => `${l.hhmm} ${l.text}`), glow: glowNow(), listening: !!S.listening };
    }

    // ================================================================ the start-up wait (R-SCR-57)
    let ready = false;
    let readyFails = 0;
    let readyTimer = 0;
    let readyWaiter = null;
    function readyNow() {
        ready = true;
        clearTimeout(readyTimer);
        const fn = readyWaiter;
        readyWaiter = null;
        if (fn) fn();
    }
    async function pollReady() {
        readyTimer = 0;
        if (ready || !attached) return;
        const ctl = new AbortController();
        const cut = setTimeout(() => ctl.abort(), 4000); // startup.js: an answer slower than 4 s counts as a failure
        try {
            const r = await W.fetch('/api/ready', { cache: 'no-store', signal: ctl.signal });
            if (r.status === 404) readyFails = READY_MAX_FAILS; // an older server: nothing to wait on
            else if (!r.ok) readyFails++;
            else {
                const d = await r.json();
                readyFails = 0;
                if (!d || typeof d !== 'object' || d.all === true) return readyNow();
            }
        } catch (e) {
            readyFails++;
        } finally {
            clearTimeout(cut);
        }
        if (readyFails >= READY_MAX_FAILS) return readyNow(); // unreachable: shown anyway, never left waiting (startup.js)
        readyTimer = setTimeout(pollReady, READY_POLL_MS);
    }
    // The opening title calls this when its 5.6 s are up: it ends then, or when her server says it is ready, whichever is later.
    // With the bridges off, reduced motion or a hidden tab it ends at once (startup.js bootShowAll).
    function whenReady(fn) {
        if (!attached || ready || paused || reduced() || D().hidden) return fn();
        readyWaiter = fn;
        if (!readyTimer) pollReady();
    }

    // ================================================================ the confirm box (control-bar.js ask)
    function ask(title, text, opts) {
        const noCancel = !!(opts && opts.noCancel);
        const box = byId('cbf-ask');
        if (!box || !box.hidden) return Promise.resolve(false); // one box at a time: a second press behind it answers no
        const okB = box.querySelector('.cbfOk');
        const noB = box.querySelector('.cbfCancel');
        return new Promise(resolve => {
            const before = D().activeElement;
            const close = answer => {
                box.hidden = true;
                okB.removeEventListener('click', onOk);
                noB.removeEventListener('click', onNo);
                box.removeEventListener('mousedown', onOutside);
                D().removeEventListener('keydown', onKey, true);
                if (before && before.focus) before.focus();
                resolve(answer);
            };
            const onOk = () => close(true);
            const onNo = () => close(false);
            const onOutside = e => {
                if (e.target === box) close(false);
            };
            const onKey = e => {
                e.stopPropagation(); // while the box is open no other key of the page is heard
                if (e.key === 'Escape') {
                    e.preventDefault();
                    close(false);
                } else if (e.key === 'Tab') {
                    e.preventDefault();
                    const bs = [noB, okB].filter(b => !b.hidden);
                    bs[(bs.indexOf(D().activeElement) + (e.shiftKey ? bs.length - 1 : 1)) % bs.length].focus();
                }
            };
            box.querySelector('.cbfAskT').textContent = title;
            box.querySelector('.cbfAskX').textContent = text;
            noB.hidden = noCancel;
            okB.addEventListener('click', onOk);
            noB.addEventListener('click', onNo);
            box.addEventListener('mousedown', onOutside);
            D().addEventListener('keydown', onKey, true);
            box.hidden = false;
            (noCancel ? okB : noB).focus(); // focus starts on Cancel, so a stray Enter never stops her
        });
    }

    // ================================================================ stop and restart (R-SCR-58, R-SCR-59)
    function dimAndClose() {
        const b = D().body;
        b.style.transition = 'opacity .6s ease';
        b.style.opacity = '0.35';
        // Chrome lets a page close itself only when nothing came before it in its tab (the start script's tab); else it goes blank.
        W.close();
        setTimeout(() => W.location.replace('about:blank'), 400);
    }
    async function post(path) {
        const ctl = new AbortController();
        const t = setTimeout(() => ctl.abort(), 5000);
        try {
            return await W.fetch(path, { method: 'POST', signal: ctl.signal });
        } finally {
            clearTimeout(t);
        }
    }
    async function stopKhadijah(confirmFirst) {
        const sb = byId('stopBtn');
        const rb = byId('restartBtn');
        if (!sb || sb.disabled) return; // already shutting down
        if (confirmFirst && !(await ask(STOP_TITLE, STOP_TEXT))) return;
        stopping = true;
        sb.disabled = rb.disabled = true;
        sb.textContent = 'Shutting down…';
        try {
            await post('/api/kill');
        } catch (e) {
            /* the server may drop the connection while it stops */
        }
        dimAndClose();
    }
    async function restartKhadijah(confirmFirst) {
        const sb = byId('stopBtn');
        const rb = byId('restartBtn');
        if (!sb || sb.disabled) return;
        if (confirmFirst && !(await ask(RESTART_TITLE, RESTART_TEXT))) return;
        stopping = true;
        sb.disabled = rb.disabled = true;
        rb.textContent = 'Restarting…';
        try {
            const r = await post('/api/restart');
            if (r && r.status >= 400) {
                // the server answered no (409: the start script is missing): nothing was stopped
                let body = null;
                try {
                    body = await r.json();
                } catch (e) {
                    /* not JSON */
                }
                stopping = false;
                sb.disabled = rb.disabled = false;
                rb.textContent = 'RESTART ' + HER_NAME_UP;
                ask('RESTART ' + HER_NAME_UP, (body && body.note) || 'The restart did not start.', { noCancel: true });
                return;
            }
        } catch (e) {
            /* a timeout, or the server dropping the connection while it stops */
        }
        dimAndClose(); // the start script opens her page again in a fresh tab
    }

    // ================================================================ the page reloads itself after a restart (R-SCR-60)
    // The page notes her server's start id a few seconds after it loads; when her socket comes back from a DIFFERENT start, it
    // loads the new page code. The id is kept where her old page kept it, so one start never reloads twice, in this tab or another.
    let bootSeen = null;
    async function bootId() {
        try {
            const r = await W.fetch('/api/boot', { cache: 'no-store' });
            return r.ok ? (await r.json()).boot || null : null;
        } catch (e) {
            return null;
        }
    }
    function bootNote() {
        setTimeout(async () => {
            const id = await bootId();
            if (!id) return;
            bootSeen = id;
            try {
                W.localStorage.setItem(BOOT_KEY, id);
            } catch (e) {
                /* storage blocked: this tab still knows */
            }
        }, BOOT_FIRST_MS);
    }
    function bootCheck() {
        setTimeout(async () => {
            if (paused || !attached) return;
            const id = await bootId();
            if (!id || !bootSeen || id === bootSeen) return;
            try {
                W.localStorage.setItem(BOOT_KEY, id);
            } catch (e) {
                /* storage blocked: it reloads all the same */
            }
            const c = chat();
            if (c && typeof c.keepOpened === 'function') c.keepOpened(); // still the page it was, never newer than a tab opened since
            W.location.reload(); // this tab still runs the old start's page code, even if another tab has reloaded already
        }, BOOT_AGAIN_MS);
    }

    // ================================================================ the link: lost, back (R-SCR-62, R-SCR-63)
    let wasLive = false;
    let offTimer = 0;
    function linkChanged(on) {
        if (paused) return;
        if (on) {
            clearTimeout(offTimer);
            if (wasLive) {
                event('Link restored'); // shell-core.js
                bootCheck();
            }
            wasLive = true;
            if (S.held === 'alert') {
                S.held = null;
                drawGlow();
            }
        } else if (wasLive && !stopping) {
            event('Link lost');
            clearTimeout(offTimer);
            offTimer = setTimeout(() => {
                if (!live() && !paused && !stopping) glow('alert');
            }, OFFLINE_ALERT_MS);
        }
    }

    // ================================================================ the second tab (R-SCR-61)
    function pause() {
        if (paused) return;
        paused = true;
        readyNow();
        try {
            const m = window.CityBridge && window.CityBridge.mic;
            if (m && typeof m.off === 'function') m.off();
            if (m && typeof m.stopReply === 'function') m.stopReply();
        } catch (e) {
            /* the mic is not there */
        }
        const o = el('div', { id: 'paused-overlay', role: 'alert' }, PAUSED_MESSAGE);
        D().body.appendChild(o);
        W.close(); // her page did the same: Chrome closes only the start script's own tab
    }

    // ================================================================ her voice for the lines this file asks her to say
    // shell-narrate.js sends {type:'narrate', id, text}; her server speaks it with no model call. The chat bridge sends it
    // (CityBridge.chat.narrate) and plays it through her own player, as her replies, so the page has one player. false: not said.
    function say(text) {
        const c = chat();
        try {
            return !!(c && typeof c.narrate === 'function' && c.narrate(text));
        } catch (e) {
            return false;
        }
    }

    // she says nothing over herself: only while her word is STANDBY or LISTENING, her link is up and the page is not paused
    function quiet() {
        const w = byId('pillState');
        const word = w ? w.textContent.trim() : '';
        return !paused && live() && (word === 'STANDBY' || word === 'LISTENING');
    }

    // ================================================================ narration (R-SCR-65)
    let narrateTimer = 0;
    let narrateFor = null;
    const narrateAt = {};
    let agenda = null; // her month's events, from her agenda frames
    let tasks = null; // her task list, from her tasks frames
    function narrateOn() {
        try {
            return W.localStorage.getItem(NARRATE_KEY) !== 'off';
        } catch (e) {
            return true;
        }
    }
    function narrateSet(on) {
        try {
            W.localStorage.setItem(NARRATE_KEY, on ? 'on' : 'off');
        } catch (e) {
            /* not remembered, still works for this visit */
        }
        const b = byId('cbfNarrate');
        if (b) {
            b.setAttribute('aria-pressed', String(on));
            b.textContent = on ? 'Narrate: on' : 'Narrate: off';
        }
        if (!on) clearTimeout(narrateTimer);
    }
    const plural = (n, one, many) => `${n} ${n === 1 ? one : many}`;
    function narrateLine(id) {
        if (!id || id === 'home') return null;
        if (id === 'calendar') {
            if (!agenda) return 'Calendar.';
            return agenda.length ? `Calendar. ${plural(agenda.length, 'event', 'events')} this month.` : 'Calendar. Nothing on this month.';
        }
        if (id === 'tasks') {
            if (!tasks) return 'Tasks.';
            const open = tasks.filter(t => !String(t).startsWith('\u{1F4C5}')).length;
            return open ? `Tasks. ${open} open.` : 'Tasks. Nothing open.';
        }
        if (id === 'whatsapp') {
            let n = 0;
            try {
                n = typeof waTotal === 'function' ? waTotal() : 0; // eslint-disable-line no-undef
            } catch (e) {
                n = 0;
            }
            return n ? `WhatsApp. ${plural(n, 'unread message', 'unread messages')}.` : 'WhatsApp. No unread messages.';
        }
        const b = byId('menu') && byId('menu').querySelector(`[data-v="${id}"] b`);
        return b && b.textContent.trim() ? `${b.textContent.trim()}.` : null;
    }
    function narrateSection(id) {
        clearTimeout(narrateTimer);
        narrateFor = id;
        if (!narrateOn()) return;
        narrateTimer = setTimeout(() => {
            if (narrateFor !== id || !quiet()) return; // he has moved on, or she is busy
            const now = Date.now();
            if (id in narrateAt && now - narrateAt[id] < NARRATE_GAP_MS) return;
            const text = narrateLine(id);
            if (!text) return;
            if (say(text)) narrateAt[id] = now;
        }, NARRATE_WAIT_MS);
    }

    // ================================================================ the update notice (R-SCR-66) and the robot check (R-SCR-67)
    function patchNotice(d, tries) {
        const text = String(d.spoken || '').slice(0, 160);
        if (!text) return;
        if (!tries) event(`Security update: ${d.detail ? String(d.detail).split('\n')[0] : text}`);
        if (!quiet()) {
            if ((tries || 0) < PATCH_TRIES) setTimeout(() => patchNotice(d, (tries || 0) + 1), PATCH_RETRY_MS);
            else send({ type: 'patch_notice_seen' });
            return;
        }
        if (say(text)) send({ type: 'patch_notice_seen' });
    }
    function needYou(d, tries) {
        const text = String(d.spoken || '').slice(0, 160);
        if (!text) return;
        if (!tries) event(d.detail ? String(d.detail).split('\n')[0] : text, d.whole);
        if (!quiet()) {
            if ((tries || 0) < NEEDYOU_TRIES) setTimeout(() => needYou(d, (tries || 0) + 1), NEEDYOU_RETRY_MS);
            return;
        }
        say(text);
    }

    // ================================================================ what her server sends
    const sig = list => JSON.stringify(list);
    function listen() {
        const c = chat();
        if (!c || typeof c.on !== 'function') return;
        c.on('replaced', pause);
        c.on('done', d => {
            // a card's "<name> activated." and this file's own lines follow a click or a notice: no flash (ws-client.js quietReplyIds)
            if (typeof c.quietLine === 'function' && c.quietLine(d.id)) return;
            light('gold'); // a reply came in
        });
        c.on('error', d => {
            event(d.text || 'That reply failed.'); // shell-engine.js
            failAlert();
        });
        c.on('tasks', d => {
            const mine = (d.tasks || []).filter(t => !String(t).startsWith('\u{1F4C5}'));
            const changed = tasks !== null && sig(mine) !== sig(tasks.filter(t => !String(t).startsWith('\u{1F4C5}')));
            tasks = d.tasks || [];
            if (changed) event('Tasks updated');
        });
        c.on('agenda', d => {
            const ev = d.events || [];
            const changed = agenda !== null && sig(ev.map(e => [e.start_iso, e.summary])) !== sig(agenda.map(e => [e.start_iso, e.summary]));
            agenda = ev;
            if (changed) event('Calendar updated');
        });
        // WhatsApp's event lines, green glow and gold light are called by the WhatsApp bridge (bridge-whatsapp.js), where a message lands
        // a report's "Report opened" and gold light are called by the cards bridge (bridge-cards.js), where the report opens
        c.on('patch_notice', d => patchNotice(d, 0));
        c.on('need_you', d => needYou(d, 0));
    }

    // What he types or says reaches City's route(raw), whose first line (app.js, hookup-B) hands it here before the chat bridge
    // sends it: the two full phrases stop or restart her the way her buttons do, without the box (control-bar.js). What he typed
    // or said is not written on the event card (the typing bar shows it, CL-203). true: the line is taken here and goes no further.
    function typed(raw) {
        if (!attached || paused) return false; // a paused tab is not hers: the chat bridge says so
        const text = String(raw == null ? '' : raw).trim();
        const phrase = text.toLowerCase().replace(/[\s.!?]+/g, ' ').trim();
        // the package: the phrase says the name the person gave her (CITY_TEMPLATE.assistant), normalised as above
        const herName = String((W && (W.CITY_TEMPLATE || W.CITY_SETUP || {}).assistant) || '').toLowerCase().replace(/[\s.!?]+/g, ' ').trim() || 'khadijah';
        if (phrase === 'stop ' + herName || phrase === 'restart ' + herName) {
            (phrase === 'stop ' + herName ? stopKhadijah : restartKhadijah)(false);
            return true;
        }
        return false;
    }

    // ================================================================ spelling (R-SCR-68)
    // spell-suggest.js is her file, loaded as it is. It looks for her old page's two boxes when it loads, so two hidden stand-ins
    // with those ids are given to it; its handlers then serve City's message box (#q) and the WhatsApp reply box, which City draws
    // anew each time, through listeners on the document that hand her handlers the box as the event's currentTarget.
    const SPELL_BOXES = '#q, #panel .waReply input';
    function spellAt(e, fn) {
        const t = e.target;
        if (!t || !t.matches || !t.matches(SPELL_BOXES) || typeof window[fn] !== 'function') return;
        try {
            window[fn]({
                currentTarget: t,
                target: t,
                clientX: e.clientX,
                clientY: e.clientY,
                button: e.button,
                preventDefault: () => e.preventDefault()
            });
        } catch (err) {
            /* never in the way of typing */
        }
    }
    function loadSpelling() {
        const doc = D();
        if (!byId('text-input')) {
            const hold = el('div', { id: 'cbfSpellHold', hidden: '', 'aria-hidden': 'true' });
            hold.appendChild(el('input', { id: 'text-input', tabindex: '-1' }));
            hold.appendChild(el('input', { id: 'wa-reply-input', tabindex: '-1' }));
            doc.body.appendChild(hold);
        }
        let menuSeen = 0;
        doc.addEventListener('contextmenu', e => {
            menuSeen = Date.now();
            spellAt(e, 'spellOnContextMenu');
        }, true);
        doc.addEventListener('pointerdown', e => spellAt(e, 'spellOnPointerDown'), true);
        doc.addEventListener('input', e => spellAt(e, 'spellOnInput'), true);
        doc.addEventListener('focusin', e => spellAt(e, 'spellOnFocus'), true);
        // Shift+F10 and the menu key: the browser sends a contextmenu for them; where it does not, one is made at the caret.
        doc.addEventListener('keydown', e => {
            const t = e.target;
            if (!t || !t.matches || !t.matches(SPELL_BOXES)) return;
            if (!((e.key === 'F10' && e.shiftKey) || e.key === 'ContextMenu')) return;
            const at = Date.now();
            setTimeout(() => {
                if (menuSeen >= at) return;
                t.dispatchEvent(new MouseEvent('contextmenu', { bubbles: true, cancelable: true }));
            }, 80);
        }, true);
        const s = el('script', { src: '/city/home/parts/spell-suggest.js' });
        doc.body.appendChild(s);
    }

    // ================================================================ the pieces on screen
    function build() {
        const doc = D();
        // the edge glow: above the city, below the frame (painted in page order, just before the first frame piece)
        if (!byId('edgeGlow')) {
            const g = el('div', { id: 'edgeGlow', 'aria-hidden': 'true' });
            g.appendChild(el('div', { class: 'cbfWa' }));
            g.appendChild(el('div', { class: 'cbfSweep' }));
            const first = byId('brand') || byId('pill');
            if (first && first.parentNode) first.parentNode.insertBefore(g, first);
            else doc.body.appendChild(g);
        }
        // the two lights, in her pill at its top right beside the name line
        const pill = byId('pill');
        if (pill && !byId('lightGold')) {
            const box = el('div', { id: 'cbfLights', 'aria-hidden': 'false' });
            box.appendChild(el('span', { id: 'lightGold', class: 'cbfDot', title: 'Notifications', 'aria-label': 'Notifications' }));
            box.appendChild(el('span', { id: 'lightListen', class: 'cbfDot', title: 'Not listening', 'aria-label': 'Not listening' }));
            pill.appendChild(box);
        }
        // the event line (lower left, under the menu), and the narrate switch on its top row at the right
        if (!byId('events')) {
            byId('fitLog').appendChild(el('div', { id: 'events', class: 'chrome', role: 'log', 'aria-live': 'polite', 'aria-label': 'Events' }));
            const n = el('button', { type: 'button', id: 'cbfNarrate', class: 'chrome', 'aria-pressed': 'true' }, 'Narrate: on');
            n.addEventListener('click', () => narrateSet(!narrateOn()));
            byId('fitLog').appendChild(n);
        }
        // RESTART then STOP KHADIJAH, right of the message bar
        if (!byId('stopBtn')) {
            const r = el('button', { type: 'button', id: 'restartBtn', class: 'cbfBtn chrome', title: 'Restart ' + HER_NAME }, 'RESTART ' + HER_NAME_UP);
            const s = el('button', { type: 'button', id: 'stopBtn', class: 'cbfBtn chrome', title: 'Stop ' + HER_NAME }, 'STOP ' + HER_NAME_UP);
            r.addEventListener('click', () => restartKhadijah(true));
            s.addEventListener('click', () => stopKhadijah(true));
            byId('fitButtons').prepend(r);
            byId('fitStop').appendChild(s);
        }
        // SETTINGS (Khadijah 2 only, CL-364, R-PRV-36): asks Khadijah 2's own server to open its private setup page in
        // settings mode (settings_page/open-settings.ps1), never the public Settings window
        if (!byId('settingsBtn')) {
            const g = el('button', { type: 'button', id: 'settingsBtn', class: 'cbfBtn chrome', title: 'Settings' }, 'SETTINGS');
            g.addEventListener('click', async () => {
                let body = null;
                try { const res = await fetch('/api/k2-settings/open', { method: 'POST' }); body = await res.json(); } catch (_) { body = null; }
                ask('SETTINGS', (body && body.note) || 'Settings could not be started. Try again in a moment.', { noCancel: true });
            });
            byId('fitStop').appendChild(g);
        }
        // the confirm box (control-bar.js #ask-box)
        if (!byId('cbf-ask')) {
            const box = el('div', { id: 'cbf-ask', role: 'alertdialog', 'aria-modal': 'true', 'aria-labelledby': 'cbfAskT', 'aria-describedby': 'cbfAskX' });
            box.hidden = true;
            const card = el('div', { class: 'cbfAskCard glass' });
            card.appendChild(el('h2', { class: 'cbfAskT', id: 'cbfAskT' }));
            card.appendChild(el('p', { class: 'cbfAskX', id: 'cbfAskX' }));
            const bs = el('div', { class: 'cbfAskB' });
            bs.appendChild(el('button', { type: 'button', class: 'cbfCancel' }, 'Cancel'));
            bs.appendChild(el('button', { type: 'button', class: 'cbfOk' }, 'OK'));
            card.appendChild(bs);
            box.appendChild(card);
            doc.body.appendChild(box);
        }
        // the menu's clicks start narration (shell-narrate.js is called by her menu after a click)
        const menu = byId('menu');
        if (menu) {
            menu.addEventListener('click', e => {
                const b = e.target.closest && e.target.closest('button');
                if (b) narrateSection(b.dataset.tool || b.dataset.v);
            });
        }
    }

    // The event line, its switch and the buttons stand by the page's own layout (fit-screen.css): nothing here places them.
    function placeLights() {
        const pill = byId('pill');
        const box = byId('cbfLights');
        const pn = pill && pill.querySelector('.pn');
        if (!box || !pn) return;
        const p = pill.getBoundingClientRect();
        const n = pn.getBoundingClientRect();
        if (p.height < 1) return;
        const top = Math.round((n.top + n.bottom) / 2 - p.top - 5) + 'px';
        if (box.style.top !== top) box.style.top = top;
    }
    function place() {
        placeLights();
    }

    function attach(page) {
        W = page || window;
        if (attached) return;
        const proto = W.location && W.location.protocol;
        if (proto !== 'http:' && proto !== 'https:') return;
        attached = true;
        build();
        drawLines();
        drawGlow();
        drawListen();
        narrateSet(narrateOn());
        place();
        W.addEventListener('resize', place);
        setInterval(place, 300);
        if (W.document.fonts && W.document.fonts.ready) W.document.fonts.ready.then(place);
        listen();
        // the link, as the chat bridge shows it on <body> (cb-chat while her socket is open)
        const body = W.document.body;
        let on = body.classList.contains('cb-chat');
        new W.MutationObserver(() => {
            const now = body.classList.contains('cb-chat');
            if (now !== on) {
                on = now;
                linkChanged(now);
            }
        }).observe(body, { attributes: true, attributeFilter: ['class'] });
        // her own lines from her card code still on this page (shell-views.js "Opened <name>", speech-input.js's retry words)
        try {
            /* global shBus */
            if (typeof shBus !== 'undefined' && shBus && typeof shBus.on === 'function') shBus.on('event', e => e && event(e.text)); // eslint-disable-line no-undef
        } catch (e) {
            /* her shell is not on this page */
        }
        bootNote();
        if (reduced() || W.document.hidden) readyNow();
        else pollReady();
        loadSpelling();
    }

    window.CityBridge.frame = { attach, event, glow, light, state, whenReady, typed, say };
})();
