// The City hookup: hearing and speaking (Builder A). Purpose: The City hears through her own microphone path and speaks with her own
// voice player, exactly as her old screen did, and shows what she is doing on its pill. Owner: the owner. Version 1.1.0, 2026-11-15
// (1.1.0, the join: M, Space and Escape inside her open card or the Great Debate never switch her mic or stop her reply;
// 1.0.0: first build, CL-182, plan items 1-8 and 29 and the "voice ready" text of item 34, R-SCR-49 to R-SCR-56, R-SCR-76, R-SCR-81).
//
// At attach it loads her own files, in her old page's order, as script elements: sound-meter.js (the page's AudioContext and the
// meter), audio-player.js (her voice: queueAudio, finishPlayback), mic-ear.js (her ear: notices when he speaks, two seconds of silence),
// speech-input.js (her mic: M, the clip to Whisper at POST /api/stt, her own voice ignored, listening again MIC_REARM_MS after she
// finishes, her failure words) and face-live.js (her live mouth, only when her server sends pictures). The few names those files call from
// files The City does not load (core-status.js, ws-client.js, whatsapp-card.js, assistant-face.js) are given here as "seams", routed to The
// City and the chat bridge. Her ear lives only while this page has her live chat link: without it the ear is closed, and it opens again by
// itself, when his mic is on, as she says hello.
// The chat bridge (bridge-chat.js) owns the page's one socket and hands her replies here (response, audio, done, error).
//
// CityBridge.mic (the joins sheet): on(), off(), toggle(), isOn(), stopReply(), attach(); plus word(s) for The City's pill (her state
// word: STANDBY with the mic off, LISTENING only with it really on, THINKING, and TALKING only while her voice plays), and the calls
// the chat bridge and her warnings bridge make. The event line, the glow and the lights are Builder B's CityBridge.frame: this bridge
// only calls frame.event / glow / light, and copes when frame is not there.
// Plain browser script, no modules. Load after City's own script and before boot.js.
(function () {
    'use strict';
    const HER_FILES = ['/city/home/parts/sound-meter.js', '/city/home/parts/audio-player.js', '/city/home/parts/mic-ear.js', '/city/home/parts/speech-input.js', '/city/home/parts/face-live.js'];
    const VOICE_LOADING_SHOWN_MS = 20000; // core-status.js: VOICE NOT READY after a silent reply, until a reply speaks or this is up
    // How the lines of speech-input.js begin that go on her reply line: COULD_NOT_HEAR, LISTENING_OFF, TALK_LOST, REST_LOST and
    // MORE_LOST, then CARD_LOST and TALK_FULL. The mic itself did not fail
    const SHOWN_LINES = /^(I could not hear|The card cut you off|That was \d+ minutes)/;
    const ATTACHED_CLASS = 'cb-mic';

    let W = null;
    let attached = false;
    let ready = false; // her files are loaded and her mic and voice player are there
    let wantOn = false; // on() before her files finished loading
    let lastS = 'idle'; // the last state The City was given
    let shownOn = null; // what the button, the glow and the event line last said
    let shownListen = null;
    let voiceLoading = false;
    let voiceLoadingTimer = 0;
    let voiceDown = false;
    let helloSeen = false;
    let meterRaf = 0;
    let faceRaf = 0;
    let spoken = false; // the question being sent is one he spoke
    let byCard = false; // a card he opens is ending her reply and his half-spoken question
    let lineShown = false; // what she says now also stands on her reply line: not so with a line she narrates
    let unsubs = [];
    let made = []; // elements this bridge made
    let saved = null; // what attach changed in the pill and the mic button
    const seams = []; // names this bridge set on City's window
    // Keys inside her open card (#card-panel, which holds the Mission Planner's map and list, and the Great Debate's #debate-panel)
    // are the card's: M, Space and Escape pressed there never switch her mic or stop her reply. A capture listener on the document
    // marks such a key for the length of its own dispatch and stops nothing, so her card's handlers still get it; her speech-input.js
    // listener then finds setMic and interruptReply holding still.
    const CARD_AREAS = '#card-panel, #debate-panel';
    let cardKey = null;
    let keyGuard = null;

    const doc = () => W && W.document;
    const byId = id => (doc() ? doc().getElementById(id) : null);
    const q = s => (doc() ? doc().querySelector(s) : null);
    const fn = name => W && typeof W[name] === 'function';
    const call = (name, ...a) => {
        try {
            return fn(name) ? W[name](...a) : undefined;
        } catch (e) {
            return undefined;
        }
    };
    const chat = () => (W && W.CityBridge && W.CityBridge.chat) || null;
    const frame = (name, arg) => {
        try {
            const f = W && W.CityBridge && W.CityBridge.frame;
            if (f && typeof f[name] === 'function') f[name](arg);
        } catch (e) {
            /* Builder B's frame is not there yet: nothing to draw on */
        }
    };
    const her = (name, arg) => {
        try {
            const h = W && W.CityBridge && W.CityBridge.her;
            if (h && typeof h[name] === 'function') h[name](arg);
        } catch (e) {
            /* no warnings bridge */
        }
    };
    // Her files' own top-level names (let and const live in the page's global scope, not on window): read by bare name, safely.
    const herMicOn = () => {
        try {
            return !!micOn; // speech-input.js
        } catch (e) {
            return false;
        }
    };
    const voicePlaying = () => {
        if (!ready) return false;
        try {
            return !!isPlaying || audioQueue.length > 0; // audio-player.js
        } catch (e) {
            return false;
        }
    };
    // Her answer goes on, but nothing plays: its next piece is still being made (audio-player.js playNext)
    const betweenPieces = () => ready && W.orbState === 'speaking' && !voicePlaying();
    const paused = () => {
        const c = chat();
        try {
            return !!(c && typeof c.paused === 'function' && c.paused());
        } catch (e) {
            return false;
        }
    };

    function isOn() {
        if (!attached) return false;
        return ready ? herMicOn() : wantOn;
    }
    // Her ear itself, not the switch: false while it opens, the microphone is muted, the link is down, or it is deaf to her own voice and the
    // moment after it (speech-input.js)
    const hears = () => ready && !!call('micHearing');

    // ---- her state word, for The City's pillSet (app.js, hook line hookup-A)
    // THINKING and TALKING beat STANDBY (the lead's decision): STANDBY is her resting word while she does not hear.
    function word(s) {
        if (!attached) return null;
        lastS = s;
        if (voicePlaying()) return 'TALKING';
        if (s === 'speaking' && !ready) return 'TALKING'; // only the chat bridge's own player says this, as a voice source starts
        if (s === 'thinking' || betweenPieces()) return 'THINKING';
        return isOn() && hears() ? 'LISTENING' : 'STANDBY';
    }

    // ---- everything shown follows the state: the button, MIC OFF, VOICE NOT READY, the pill word, the glow, the lights, the events
    function refresh() {
        if (!attached) return;
        const on = isOn();
        if (on !== shownOn) {
            const first = shownOn === null;
            shownOn = on;
            if (!first) frame('event', on ? 'Mic on' : 'Mic off');
            frame('glow', on ? 'calm' : 'micoff');
            showButton(on);
        }
        const listen = on && hears() && !voicePlaying() && !betweenPieces() && !paused();
        if (listen !== shownListen) {
            shownListen = listen;
            frame('light', listen ? 'listen-on' : 'listen-off');
        }
        const m = byId('micOff');
        if (m) m.hidden = on;
        const v = byId('voiceNotReady');
        if (v) v.hidden = !(voiceLoading || voiceDown);
        call('pillSet', lastS);
    }

    function showButton(on) {
        const b = byId('mic');
        if (!b) return;
        b.classList.toggle('on', on);
        b.classList.toggle('cb-mic-off', !on);
        b.setAttribute('aria-pressed', String(on));
        b.setAttribute('aria-label', on ? 'Mic on' : 'Mic off');
        b.title = on ? 'Mic on (M or Space turns it off)' : 'Mic off (M or Space turns it on)';
        if (on) meterStart();
        else meterStop();
    }

    // ---- the sound meter in the mic button: her micLevel() (speech-input.js), a ring that swells with the room's loudness
    function meterStart() {
        const cv = byId('cbMicMeter');
        if (!cv || meterRaf) return;
        cv.hidden = false;
        const g = cv.getContext('2d');
        let lvl = 0;
        const step = () => {
            meterRaf = 0;
            if (!attached || !isOn()) return;
            let raw = 0;
            try {
                raw = ready && fn('micLevel') ? W.micLevel() : 0;
            } catch (e) {
                raw = 0;
            }
            lvl += (raw - lvl) * 0.35;
            const w = cv.width, h = cv.height, r0 = w * 0.36;
            g.clearRect(0, 0, w, h);
            g.lineWidth = 2;
            g.strokeStyle = 'rgba(7, 16, 20, 0.28)';
            g.beginPath();
            g.arc(w / 2, h / 2, r0, 0, Math.PI * 2);
            g.stroke();
            g.lineWidth = 2 + lvl * 3;
            g.strokeStyle = `rgba(7, 16, 20, ${0.35 + lvl * 0.55})`;
            g.beginPath();
            g.arc(w / 2, h / 2, r0 + lvl * w * 0.1, -Math.PI / 2, -Math.PI / 2 + Math.PI * 2 * Math.max(0.04, Math.min(1, lvl * 1.4)));
            g.stroke();
            meterRaf = W.requestAnimationFrame(step);
        };
        meterRaf = W.requestAnimationFrame(step);
    }
    function meterStop() {
        if (meterRaf) W.cancelAnimationFrame(meterRaf);
        meterRaf = 0;
        const cv = byId('cbMicMeter');
        if (cv) {
            cv.hidden = true;
            cv.getContext('2d').clearRect(0, 0, cv.width, cv.height);
        }
    }

    // ---- VOICE NOT READY (core-status.js setVoiceLoading / setVoiceDown)
    function setVoiceLoading(on) {
        if (voiceLoadingTimer) W.clearTimeout(voiceLoadingTimer);
        voiceLoadingTimer = 0;
        voiceLoading = !!on;
        if (voiceLoading) voiceLoadingTimer = W.setTimeout(() => setVoiceLoading(false), VOICE_LOADING_SHOWN_MS);
        refresh();
    }
    function setVoiceDown(on) {
        if (!attached || voiceDown === !!on) return;
        voiceDown = !!on;
        refresh();
    }

    // ---- the seams: names her files call from files The City does not load
    function seam(name, value) {
        if (typeof W[name] !== 'undefined') return;
        W[name] = value;
        seams.push(name);
    }
    function seamGet(name, get) {
        if (Object.prototype.hasOwnProperty.call(W, name)) return;
        Object.defineProperty(W, name, { get, set() {}, configurable: true });
        seams.push(name);
    }
    function installSeams() {
        // core-status.js
        seam('orbState', 'idle');
        seam('setOrbState', s => {
            W.orbState = s;
            call('setState', s);
            refresh();
        });
        seam('updateCoreStatus', () => refresh());
        // #status was never shown on her own page; the lines The City shows are her mic failure, with her words for how to retry, and
        // those about a question of his (SHOWN_LINES)
        seam('setStatus', (text, micReason) => { // micReason: only with a mic that failed or is muted (speech-input.js sayMicTrouble)
            if (micReason) her('micError', micReason);
            if (micReason || SHOWN_LINES.test(text)) call('reply', String(text));
        });
        // ws-client.js
        seamGet('activeReplyId', () => {
            const c = chat();
            return c && typeof c.activeId === 'function' ? c.activeId() : null;
        });
        seamGet('pagePaused', () => paused());
        // her chat link is down: this page does not have her, so its ear must not take her ear from a page that does
        seamGet('linkDown', () => {
            const c = chat();
            try {
                return !!c && !c.isLive();
            } catch (e) {
                return false;
            }
        });
        seam('cancelReply', () => {
            const c = chat();
            if (c && typeof c.cancel === 'function') c.cancel();
            else clear();
        });
        // the spoken route ends where the typed one does: City's route() hands it to her (bridge-chat.js), with "You: …" and all
        seam('sendUserText', text => {
            if (paused()) return;
            spoken = true; // route() reaches clear() in this same call
            call('route', String(text));
            spoken = false;
        });
        // whatsapp-card.js: Escape closes her WhatsApp card; The City's WhatsApp card closes with its own Escape
        seam('waClose', () => {});
        // assistant-face.js, for face-live.js: The City's face circle and its loop video are her face
        seam('kfBox', q('#pill .pf'));
        seam('kfVid', byId('pillFace'));
        seam('kfReduced', W.matchMedia ? W.matchMedia('(prefers-reduced-motion: reduce)') : { matches: false, addEventListener() {} });
        seam('kfOn', true);
        seam('kfOK', () => {
            const v = byId('pillFace');
            return !!v && !v.error && v.readyState >= 2;
        });
        // speech-input.js looks up her old Mic button and its label at load; they stay hidden, The City's #mic shows the state
        if (!byId('mic-toggle')) {
            const t = doc().createElement('span');
            t.id = 'mic-toggle';
            t.hidden = true;
            t.setAttribute('aria-hidden', 'true');
            const l = doc().createElement('span');
            l.id = 'mic-label';
            t.appendChild(l);
            doc().body.appendChild(t);
            made.push(t);
        }
    }

    // ---- her files
    function loadHer() {
        let left = HER_FILES.length;
        const one = () => {
            if (--left === 0) herLoaded();
        };
        for (const src of HER_FILES) {
            const s = doc().createElement('script');
            s.src = src;
            s.async = false; // in order, as her old page loaded them
            s.onload = one;
            s.onerror = one;
            doc().head.appendChild(s);
            made.push(s);
        }
    }
    function herLoaded() {
        if (!attached) return;
        ready = fn('createMicEar') && fn('setMic') && fn('queueAudio') && fn('startListening') && fn('interruptReply');
        if (!ready) {
            console.warn('The City: her mic and voice files did not load; the chat bridge plays her voice itself.');
            return;
        }
        // M, Space and Escape inside her open card leave her mic and her reply alone (see CARD_AREAS)
        const setM = W.setMic;
        W.setMic = (v, byHand) => (cardKey ? undefined : setM(v, byHand));
        const stopR = W.interruptReply;
        W.interruptReply = () => (cardKey ? undefined : stopR());
        // her listening, as it really is (speech-input.js setListening): the MIC warning clears when listening starts
        const setL = W.setListening;
        W.setListening = v => {
            setL(v);
            if (v) her('micOk');
            refresh();
        };
        // and it clears as the microphone is unmuted, also while she speaks and does not listen yet
        const setU = W.setMicMuted;
        W.setMicMuted = v => {
            setU(v);
            if (!v) her('micOk');
            refresh();
        };
        if (fn('flFrames')) {
            const c = chat();
            if (c && typeof c.on === 'function') unsubs.push(c.on('face_frames', d => call('flFrames', d)));
            if (helloSeen) call('flResetWanted');
        }
        if (wantOn && !herMicOn()) {
            wantOn = false;
            call('getAudioCtx');
            call('setMic', true, true);
        } else if (herMicOn()) call('startListening'); // M came before the last file, and a hello since then stopped her (hushBrowser)
        refresh();
    }

    // ---- what the chat bridge hands over (her ws-client.js handlers, word for word where they apply)
    function response(d, speak) {
        setVoiceLoading(d.voice_unready);
        if (d.voice_unready) call('shLogEvent', 'The voice is not ready: this reply is silent');
        if (ready && speak && d.audio && d.face && fn('flBegin')) {
            call('flBegin', d.id); // her live face: pictures follow (face-live.js)
            faceStart();
        }
        // Told before audio(): what she says aloud he need not read. A line she narrates is not written, so it covers nothing.
        const c = chat();
        const line = byId('reply');
        lineShown = !!line && line.textContent.endsWith(String(d.text || ''));
        if (lineShown) call('lineWritten', !!c && typeof c.quietLine === 'function' && c.quietLine(d.id));
        audio(d, speak);
    }
    function audio(d, speak) {
        if (!ready) return false;
        try {
            moreAudioExpected = !!d.more && !!speak; // audio-player.js
        } catch (e) {
            /* not loaded */
        }
        if (d.audio && speak) call('queueAudio', d.audio, d.chunk);
        return true;
    }
    function done() {
        if (!ready) return false;
        try {
            moreAudioExpected = false;
        } catch (e) {
            /* not loaded */
        }
        if (voicePlaying()) return true; // her voice is still speaking: audio-player.js (finishPlayback) puts her state and the mic back
        call('flEnd');
        call('setOrbState', 'listening');
        W.setTimeout(() => call('startListening'), mrearm());
        return true;
    }
    function error() {
        if (!ready) return false;
        try {
            moreAudioExpected = false;
        } catch (e) {
            /* not loaded */
        }
        if (!voicePlaying()) call('flEnd');
        call('lineWritten'); // the chat bridge writes that it failed
        call('setOrbState', 'idle');
        W.setTimeout(() => call('startListening'), mrearm()); // her ear is still paused when the reply failed between two pieces of her voice
        return true;
    }
    const mrearm = () => {
        try {
            return MIC_REARM_MS; // core.js
        } catch (e) {
            return 500;
        }
    };
    // Her voice was cut: she listens again after a beat, and not to the tail of it (as audio-player.js finishPlayback)
    function rearm() {
        try {
            listenBlockedUntil = Date.now() + 600; // speech-input.js
        } catch (e) {
            /* not loaded */
        }
        W.setTimeout(() => call('startListening'), mrearm());
    }
    // Her voice and the half-heard speech go (ws-client.js cancelReply's page side). Her state leaves TALKING. His own spoken question
    // comes here too, and must not cut the next one, which he may have begun already.
    function clear() {
        if (!ready) return;
        const cut = voicePlaying() || W.orbState === 'speaking';
        call('clearAudio');
        if (W.orbState === 'speaking') {
            W.orbState = 'idle';
            call('setState', 'idle'); // her face rests too
        }
        if (W.linkDown) call('closeEar');
        else {
            if (!spoken) call('clearPendingSpeech', byCard);
            if (cut) rearm();
        }
        refresh();
    }
    // bridge-menu.js: she says the name of a card he opens, which ends her reply and his half-spoken question. clear() comes in this same
    // call, and only so can it tell a card from typing and Escape.
    function cardOpens(announce) {
        byCard = true;
        try {
            announce();
        } finally {
            byCard = false;
        }
    }
    // The speaker was turned off while she talks: her voice stops, and the mic comes back as when she finishes.
    function stopVoice() {
        if (!ready || !(voicePlaying() || betweenPieces())) return;
        call('clearAudio');
        if (lineShown) call('lineWritten'); // he reads the rest of it
        call('setOrbState', 'listening');
        rearm();
    }
    // Another tab took her (bridge-chat.js, before it marks the page paused): the browser's own voice, her ear and her reply stop here,
    // in this one call. Her server may close the link only seconds later, and once the page is paused setMic() does nothing.
    function pause() {
        hushBrowser();
        cardKey = null; // a key pressed in her card a moment ago must not hold the mic open
        if (herMicOn()) call('setMic', false); // also while her last file still loads; it ends her reply too
        else {
            call('cancelReply');
            call('setOrbState', 'idle');
        }
        wantOn = false;
        refresh();
    }

    // ---- her live mouth: face-live.js draws on a canvas in her face circle while her voice plays (her kfStep's part)
    function faceStart() {
        if (faceRaf) return;
        const step = () => {
            faceRaf = 0;
            if (!attached || !fn('flStep')) return;
            let live = false;
            try {
                live = W.flStep();
            } catch (e) {
                live = false;
            }
            const v = byId('pillFace');
            if (v) v.style.visibility = live ? 'hidden' : '';
            if (fn('flBusy') && W.flBusy()) faceRaf = W.requestAnimationFrame(step);
            else if (v) v.style.visibility = '';
        };
        faceRaf = W.requestAnimationFrame(step);
    }

    // The browser may still be saying aloud that she is not connected (City's reply()): it is no longer true, and she would hear it as
    // his. Another tab may have her now, too, and this one is then silent.
    function hushBrowser() {
        try {
            const voice = W.speechSynthesis;
            if (!voice.speaking && !voice.pending) return;
            voice.cancel();
            listenBlockedUntil = Date.now() + 600; // speech-input.js; the echo of it, as in rearm()
            call('stopListening'); // M was pressed before her hello: she does not say she listens in that time (onHello starts her again)
        } catch (e) {
            /* a browser with no voice, or her files are not loaded */
        }
    }

    // ---- a new connection knows nothing (ws-client.js resetSessionState and onopen)
    function onHello() {
        helloSeen = true;
        setVoiceLoading(false);
        hushBrowser();
        if (!ready) return;
        call('setOrbState', 'idle');
        call('flEnd');
        call('flResetWanted'); // tells her server whether this page can show her live face
        if (herMicOn()) W.setTimeout(() => call('startListening'), 300);
    }

    // ---- the joins sheet's calls
    function on() {
        if (!attached || paused()) return;
        if (!ready) {
            wantOn = true;
            refresh();
            return;
        }
        if (!herMicOn()) {
            call('getAudioCtx');
            call('setMic', true, true);
        }
    }
    function off() {
        if (!attached) return;
        wantOn = false;
        if (ready && herMicOn()) call('setMic', false);
        refresh();
    }
    // The mic button, M and Space: a deliberate switch by hand, as her own button (speech-input.js: off by hand also closes the card)
    function toggle() {
        if (!attached) return;
        if (!ready) {
            wantOn = !wantOn && !paused();
            refresh();
            return;
        }
        call('getAudioCtx');
        call('setMic', !herMicOn(), true);
    }
    // Escape's stop (speech-input.js interruptReply), for the other bridges
    function stopReply() {
        if (!attached) return;
        if (ready) call('interruptReply');
        else {
            const c = chat();
            if (c && typeof c.cancel === 'function') c.cancel();
        }
    }

    // ---- the pill's line under her state word: MIC OFF and VOICE NOT READY before the model name; no "voice ready"
    function dressPill() {
        const pm = q('#pill .pm');
        const model = byId('pillModel');
        saved = { texts: [], mic: null };
        if (pm) {
            for (const n of [...pm.childNodes]) {
                if (n.nodeType === 3 && /voice ready/i.test(n.textContent)) {
                    saved.texts.push([n, n.textContent]);
                    n.textContent = '';
                }
            }
            const tag = (id, text, hidden) => {
                let e = byId(id);
                if (!e) {
                    e = doc().createElement('span');
                    e.id = id;
                    e.className = 'cb-tag';
                    e.textContent = text;
                    made.push(e);
                }
                e.hidden = hidden;
                if (model && model.parentNode === pm) pm.insertBefore(e, model);
                else pm.insertBefore(e, pm.firstChild);
                return e;
            };
            tag('micOff', 'MIC OFF', false);
            tag('voiceNotReady', 'VOICE NOT READY', true);
            if (model && model.parentNode === pm) pm.insertBefore(byId('voiceNotReady'), model);
        }
        const b = byId('mic');
        if (b) {
            saved.mic = { label: b.getAttribute('aria-label'), title: b.title, cls: b.className };
            if (!byId('cbMicMeter')) {
                const cv = doc().createElement('canvas');
                cv.id = 'cbMicMeter';
                cv.className = 'cb-meter';
                cv.width = 84;
                cv.height = 84;
                cv.hidden = true;
                cv.setAttribute('aria-hidden', 'true');
                b.appendChild(cv);
                made.push(cv);
            }
        }
    }

    function attach(page) {
        if (attached) detach();
        W = page;
        if (!W || !W.document || !W.document.body) return;
        attached = true;
        ready = false;
        wantOn = false;
        shownOn = null;
        shownListen = null;
        voiceLoading = false;
        voiceDown = false;
        helloSeen = false;
        lastS = 'idle';
        W.document.body.classList.add(ATTACHED_CLASS);
        dressPill();
        installSeams();
        const c = chat();
        if (c && typeof c.on === 'function') unsubs.push(c.on('hello', onHello));
        keyGuard = e => {
            const k = e.key;
            if (!(k === 'm' || k === 'M' || k === ' ' || k === 'Spacebar' || e.code === 'Space' || k === 'Escape')) return;
            const a = W.document.activeElement;
            if (!a || typeof a.closest !== 'function' || !a.closest(CARD_AREAS)) return;
            cardKey = e;
            W.setTimeout(() => {
                if (cardKey === e) cardKey = null;
            }, 0);
        };
        W.document.addEventListener('keydown', keyGuard, true);
        refresh();
        loadHer();
    }

    function detach() {
        if (!W) return;
        if (ready && herMicOn()) call('setMic', false);
        attached = false;
        ready = false;
        meterStop();
        if (faceRaf) W.cancelAnimationFrame(faceRaf);
        faceRaf = 0;
        if (voiceLoadingTimer) W.clearTimeout(voiceLoadingTimer);
        voiceLoadingTimer = 0;
        for (const u of unsubs) {
            try {
                if (typeof u === 'function') u();
            } catch (e) {
                /* gone */
            }
        }
        unsubs = [];
        if (keyGuard) W.document.removeEventListener('keydown', keyGuard, true);
        keyGuard = null;
        cardKey = null;
        if (saved) {
            for (const [n, t] of saved.texts) n.textContent = t;
            const b = byId('mic');
            if (b && saved.mic) {
                b.className = saved.mic.cls;
                if (saved.mic.label === null) b.removeAttribute('aria-label');
                else b.setAttribute('aria-label', saved.mic.label);
                b.title = saved.mic.title;
                b.removeAttribute('aria-pressed');
            }
        }
        saved = null;
        for (const e of made) if (e.tagName !== 'SCRIPT') e.remove(); // her loaded code stays: a script cannot be unloaded
        made = [];
        if (W.document.body) W.document.body.classList.remove(ATTACHED_CLASS);
    }

    window.CityBridge = window.CityBridge || {};
    window.CityBridge.mic = {
        attach,
        detach,
        on,
        off,
        toggle,
        isOn,
        stopReply,
        word,
        isAttached: () => attached,
        voiceReady: () => attached && ready,
        // for the chat bridge and the warnings bridge
        response,
        audio,
        done,
        error,
        clear,
        cardOpens,
        stopVoice,
        pause,
        setVoiceDown,
        playing: () => voicePlaying()
    };
})();
