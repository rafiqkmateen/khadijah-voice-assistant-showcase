// Her ear: notices when he starts and stops speaking, and hands over each question as one sound clip.
// Owns: createMicEar() and the sound held in memory while it is judged; it keeps no sound anywhere else. The one place it sends sound is
// her own program on this laptop, which says of each piece whether it is a voice (earOpenDetector).
// It opens the microphone stream, cuts the sound into short pieces (mic-ear-worklet.js) and asks a detector about each one.
// Who hears the clip, what the screen says and when she may listen are not decided here: the page passes those in.
// A microphone muted by Windows or a headset button is no fault: it stays open, the sound so far is forgotten, she never says she is
// listening meanwhile, and she hears again by herself, from the moment it is unmuted.
//
// The detector can be passed in too; without one it is earOpenDetector(). The contract: openDetector() gives a Promise of
// { judge, reset, close }.
//   judge(piece)  a Float32Array of EAR_PIECE samples (-1 to 1) at EAR_RATE, asked in the order of the sound. Gives a Promise of true
//                 (a voice) or false. Answers may arrive late and in any order. The piece is only read: never changed or transferred.
//                 It rejects only when the detector has given up, and every later piece then rejects too: that is a fault.
//                 A detector behind a connection keeps its unanswered pieces and reconnects by itself, inside EAR_PATIENCE_SECONDS.
//   reset()       forget the sound so far: the next piece begins afresh. What was asked before may stay unanswered.
//   close()       done with it; called once.

const EAR_RATE = 16000; // samples a second: what the detector and Whisper both work with
const EAR_PIECE = 512; // samples in one piece (32 ms), the size the detector takes
const EAR_BEFORE_PIECES = 16; // held from before the first voice (at least half a second), so the start of a word is never cut
const EAR_CAP_SECONDS = 30; // one part of a long question: Whisper wrote out 30 s in 6 to 7 s (its small model), and the server gives up at 45
const EAR_LONGEST_MINUTES = 5; // the longest question: then what she has is asked and the next one begins. Set here and nowhere else
const EAR_PATIENCE_SECONDS = 15; // sound sent and still unanswered, or an opening that never ends: more than this is a fault
const EAR_WORKLET = '/city/home/parts/mic-ear-worklet.js';
const EAR_RETRY_MS = [300, 1000, 3000]; // the waits before trying a lost detector link again
const EAR_NO_RETRY = [4000, 4001]; // her program closed the link for good: a newer ear took over, or it has no detector

function earOpenMic() {
    return navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } });
}

// The voice detector in her program, over a link of its own: the contract at the top of this file. A piece travels as one frame,
// little-endian: its number, 1 when the detector must begin afresh before it (else 0), then the samples.
// It has no time limit of its own for a link that hangs: the ear's EAR_PATIENCE_SECONDS covers that.
function earOpenDetector() {
    return new Promise((opened, refused) => {
        const waiting = new Map(); // number -> { frame, resolve, reject }: not answered yet, in the order of the sound
        let link = null; // the current one; what an older one still says is ignored
        let ready = false; // the current link takes sound
        let wasReady = false;
        let failures = 0; // links lost since the last answer
        let timer = null;
        let number = 0; // only ever rises, so that a late answer can never settle a newer piece
        let fresh = false;
        let over = null; // why it gave up or was closed

        function connect() {
            const mine = (link = new WebSocket(`ws://${location.host}/ws/mic`)); // her page is http only
            mine.onmessage = event => mine === link && heard(JSON.parse(event.data));
            mine.onclose = event => mine === link && lost(event.code);
        }

        function heard(news) {
            if (news.ready) {
                ready = wasReady = true;
                for (const asked of waiting.values()) link.send(asked.frame);
                opened({ judge, reset, close });
                return;
            }
            const asked = waiting.get(news.piece);
            if (!asked) return; // forgotten meanwhile
            waiting.delete(news.piece);
            failures = 0;
            asked.resolve(news.voice);
        }

        // A link that was never ready is not tried again: this opening may be a forgotten one, and would push out the ear that replaced it.
        function lost(code) {
            link = null;
            ready = false;
            if (wasReady && !EAR_NO_RETRY.includes(code) && failures < EAR_RETRY_MS.length) {
                timer = setTimeout(connect, EAR_RETRY_MS[failures++]);
                return;
            }
            over = new Error(`the voice detector link closed (${code})`);
            refused(over); // means nothing once it has opened
            waiting.forEach(asked => asked.reject(over));
            waiting.clear();
        }

        function judge(piece) {
            if (over) return Promise.reject(over);
            const frame = new DataView(new ArrayBuffer(8 + EAR_PIECE * 4));
            frame.setUint32(0, ++number, true);
            frame.setUint32(4, fresh ? 1 : 0, true);
            piece.forEach((sample, i) => frame.setFloat32(8 + i * 4, sample, true));
            fresh = false;
            if (ready) link.send(frame.buffer);
            return new Promise((resolve, reject) => waiting.set(number, { frame: frame.buffer, resolve, reject }));
        }

        // The wish to begin afresh travels in the next frame, so it keeps its place in the sound and needs no link now.
        function reset() {
            waiting.clear();
            fresh = true;
        }

        function close() {
            over = new Error('the voice detector link was closed');
            clearTimeout(timer);
            waiting.clear();
            const last = link;
            link = null;
            if (last) last.close();
        }

        connect();
    });
}

// One closing step: what it throws, now or later, never skips the next one.
function earQuietly(step) {
    try {
        Promise.resolve(step()).catch(() => {});
    } catch (e) {
        /* already closed */
    }
}

function earStopStream(stream) {
    earQuietly(() => stream.getTracks().forEach(track => earQuietly(() => track.stop())));
}

function earMicReason(error) {
    return error && (error.name === 'NotAllowedError' || error.name === 'SecurityError') ? 'not-allowed' : 'audio-capture';
}

// The pieces as one WAV file: 16-bit, one channel, EAR_RATE.
function earWav(pieces) {
    const bytes = pieces.reduce((sum, piece) => sum + piece.length, 0) * 2;
    const view = new DataView(new ArrayBuffer(44 + bytes));
    const word = (at, text) => [...text].forEach((letter, i) => view.setUint8(at + i, letter.charCodeAt(0)));
    word(0, 'RIFF');
    view.setUint32(4, 36 + bytes, true);
    word(8, 'WAVEfmt ');
    view.setUint32(16, 16, true); // the size of this part
    view.setUint16(20, 1, true); // plain samples
    view.setUint16(22, 1, true); // one channel
    view.setUint32(24, EAR_RATE, true);
    view.setUint32(28, EAR_RATE * 2, true);
    view.setUint16(32, 2, true);
    view.setUint16(34, 16, true);
    word(36, 'data');
    view.setUint32(40, bytes, true);
    let at = 44;
    for (const piece of pieces) {
        for (const sample of piece) {
            view.setInt16(at, Math.round(Math.max(-1, Math.min(1, sample)) * 32767), true);
            at += 2;
        }
    }
    return new Blob([view.buffer], { type: 'audio/wav' });
}

// A failure in the page's own code must not stop her hearing.
function earTell(callback, ...news) {
    try {
        callback(...news);
    } catch (e) {
        console.warn('mic-ear:', e);
    }
}

// Cuts judged sound into questions: add(samples, voice) takes each piece in the order of the sound, drop() forgets what is held and
// gives { rest } when that is a loss to tell of (onLost), else null.
function earQuestions({ silenceMs, onVoice, onQuiet }) {
    const quietEnd = Math.ceil((silenceMs / 1000) * (EAR_RATE / EAR_PIECE));
    const capPieces = Math.floor(EAR_CAP_SECONDS * (EAR_RATE / EAR_PIECE));
    const mostParts = Math.max(1, Math.round((EAR_LONGEST_MINUTES * 60) / EAR_CAP_SECONDS));
    let before = []; // the last quiet pieces, for the start of the next clip
    let clip = null; // the part under way
    let quiet = 0; // quiet pieces in a row until now
    let parts = 0; // full parts that are out of a question whose end has not been told
    let goesOn = false; // the limit ended the last question while he spoke on: this one is the rest of it

    function add(samples, voice) {
        quiet = voice ? 0 : quiet + 1;
        if (!clip) {
            before.push(samples);
            if (voice) {
                clip = before;
                before = [];
                if (!parts) earTell(onVoice);
                return;
            }
            if (!parts && before.length > EAR_BEFORE_PIECES) before.shift(); // between two parts all of it is kept
            if (quiet < quietEnd) return;
            goesOn = false;
            if (!parts) return;
            parts = 0;
            before = before.slice(-EAR_BEFORE_PIECES);
            earTell(onQuiet, null, false, false, false);
            return;
        }
        clip.push(samples);
        const ended = quiet >= quietEnd;
        if (!ended && clip.length < capPieces) return;
        const done = clip;
        clip = null;
        const rest = goesOn;
        const limit = !ended && parts + 1 >= mostParts;
        parts = ended || limit ? 0 : parts + 1;
        goesOn = limit || (goesOn && parts > 0);
        // After his quiet its last half second also begins the next question; after a full part the next goes on where this one ended.
        before = ended ? done.slice(-EAR_BEFORE_PIECES) : [];
        earTell(onQuiet, earWav(done), parts > 0, limit, rest); // the page may call the ear back from here: nothing after it
    }

    function drop() {
        const lost = parts || (goesOn && clip) ? { rest: goesOn } : null;
        before = [];
        clip = null;
        quiet = parts = 0;
        goesOn = false;
        return lost;
    }

    return { add, drop };
}

// openStream()    gives a Promise of a microphone stream. The ear owns it from then on: it stops its tracks when it closes.
// openDetector()  the contract at the top of this file.
// blocked()       true while her own voice is out, and for a moment after it: sound arriving then is dropped. Call pause() before she
//                 speaks and start() after, so that sound of hers which arrives late is dropped too.
// silenceMs       this much quiet ends a question. It is counted in judged sound, not by the clock, so a slow detector never cuts one.
// onVoice()       a question began.
// onQuiet(clip, more, limit, rest)  a WAV Blob. `more`: it is a full part of EAR_CAP_SECONDS and the question goes on. After one with more =
//                 true comes exactly one of: onQuiet(clip or null, false), the question ended (null: only quiet came after the last
//                 part), or onLost(). `limit`: he spoke on, but EAR_LONGEST_MINUTES are up: this question ends here and the next one begins.
//                 `rest`: the clip is from what he said on after the limit, until his next two seconds of quiet.
// onLost(rest)    a pause, a new start, a mute, a stop, a fault or her voice threw away a question of which a part is out. `rest`: it is
//                 what he said on after the limit, and is told with no part out too. Any other half question goes and nothing is told.
// onFault(reason) 'not-allowed', 'audio-capture' (no microphone, busy, unplugged) or 'voice-detector'. Told once, everything is closed,
//                 and it never opens again by itself.
// onChange()      whether she hears may have changed by itself: the microphone was muted or unmuted, or the browser put the sound to
//                 sleep or woke it. Ask state() and muted(). It can come while paused or still starting. Never told for a fault.
// Gives { start, pause, stop, state, muted }. start() opens the ear, or begins afresh when it is open; its Promise says true when she
// is listening, false when that failed, the microphone is muted, or it was paused or stopped meanwhile, and it never rejects.
// state() says off, starting, listening, muted, paused or fault. muted() says whether the open microphone is muted, also while paused.
function createMicEar({ openStream = earOpenMic, openDetector = earOpenDetector, blocked, silenceMs, onVoice, onQuiet, onLost, onFault, onChange }) {
    const questions = earQuestions({ silenceMs, onVoice, onQuiet });

    let state = 'off'; // off, starting, listening, paused, fault
    let opening = 0; // raised by every close: what arrives for an older opening is closed at once
    let open = null; // { stream, ctx, source, node, detector }, filled in as they arrive
    let started = null; // { promise, settle } of a start() still waiting for its answer
    let deaf = false; // pause() came while starting
    let limit = null; // the timer on an opening, or on waking the sound

    let heardFrom = 0; // sound from before this moment is not for her
    let memory = 0; // raised by forget(): an answer about forgotten sound is ignored
    let clean = true; // nothing has been judged since the last forget()
    let waiting = []; // { samples, answered, voice }: sent to the detector, in the order of the sound

    // ---- opening and closing
    function start() {
        if (state === 'starting') {
            deaf = false;
            return started.promise;
        }
        if (open) {
            state = 'listening';
            heardFrom = Date.now();
            forget();
            if (current() !== 'starting') return Promise.resolve(current() === 'listening'); // muted, or forget() ended in a fault
            return awaitStart(); // the sound is asleep: soundChanged() answers
        }
        state = 'starting';
        deaf = false;
        open = {};
        const answer = awaitStart();
        openAll(opening, open);
        return answer;
    }

    function awaitStart() {
        if (!started) {
            started = {};
            started.promise = new Promise(resolve => (started.settle = resolve));
        }
        return started.promise;
    }

    function answerStart() {
        if (started) started.settle(current() === 'listening');
        started = null;
    }

    // While the microphone is muted, or the browser has put the sound to sleep, she hears nothing, so she is not listening.
    function current() {
        if (state !== 'listening') return state;
        if (isMuted()) return 'muted';
        return open.ctx.state === 'running' ? 'listening' : 'starting';
    }

    function isMuted() {
        return Boolean(open && open.stream && open.stream.getAudioTracks().some(track => track.muted));
    }

    async function openAll(mine, parts) {
        try {
            const stream = await openStream(); // no time limit: he may take a minute to allow it
            if (mine !== opening) {
                earStopStream(stream);
                return;
            }
            parts.stream = stream;
            const tracks = stream.getAudioTracks();
            tracks.forEach(track => {
                track.addEventListener('ended', () => fault(mine, 'audio-capture'));
                track.addEventListener('mute', () => muteChanged(mine));
                track.addEventListener('unmute', () => muteChanged(mine));
            });
            if (!tracks.some(track => track.readyState === 'live')) throw new Error('no live microphone');
        } catch (e) {
            fault(mine, earMicReason(e));
            return;
        }
        limitTime(mine);
        try {
            const ctx = (parts.ctx = new AudioContext({ sampleRate: EAR_RATE })); // the browser resamples the microphone to this
            ctx.onstatechange = () => soundChanged(mine);
            await Promise.all([takeDetector(mine, parts), ctx.audioWorklet.addModule(EAR_WORKLET)]);
            if (ctx.state !== 'running') await ctx.resume();
            if (mine !== opening) return;
            if (ctx.state !== 'running') throw new Error('the sound did not start');
            connect(mine, parts);
        } catch (e) {
            fault(mine, 'voice-detector', e);
            return;
        }
        clearLimit();
        state = deaf ? 'paused' : 'listening';
        answerStart();
        if (isMuted()) earTell(onChange); // muted before it opened: no event will say so
    }

    async function takeDetector(mine, parts) {
        const detector = await openDetector();
        if (mine === opening) parts.detector = detector;
        else earQuietly(() => detector.close());
    }

    function connect(mine, parts) {
        parts.source = parts.ctx.createMediaStreamSource(parts.stream);
        parts.node = new AudioWorkletNode(parts.ctx, 'mic-ear', {
            channelCount: 1,
            channelCountMode: 'explicit',
            processorOptions: { piece: EAR_PIECE }
        });
        parts.node.port.onmessage = event => hear(event.data);
        parts.node.onprocessorerror = () => fault(mine, 'voice-detector');
        parts.source.connect(parts.node);
        parts.node.connect(parts.ctx.destination); // it puts out silence; without this the browser would not run it
    }

    // The browser may put the sound to sleep while she listens: wake it, or say so.
    function soundChanged(mine) {
        if (mine !== opening || state === 'starting') return;
        if (open.ctx.state === 'running') {
            clearLimit();
            answerStart();
        } else {
            if (limit === null) limitTime(mine);
            open.ctx.resume().catch(() => fault(mine, 'voice-detector'));
        }
        earTell(onChange);
    }

    // Muted or unmuted: what was heard until now is not for her. No fault: a closed microphone would never say it is unmuted.
    function muteChanged(mine) {
        if (mine !== opening) return;
        heardFrom = Date.now();
        forget();
        if (mine === opening) earTell(onChange); // forget() can end in a fault
    }

    function limitTime(mine) {
        limit = setTimeout(() => fault(mine, 'voice-detector'), EAR_PATIENCE_SECONDS * 1000);
    }

    function clearLimit() {
        clearTimeout(limit);
        limit = null;
    }

    function stop() {
        state = 'off';
        closeAll();
    }

    function fault(mine, reason, cause) {
        if (mine !== opening) return;
        if (cause) console.warn('mic-ear:', reason, cause);
        state = 'fault';
        closeAll();
        earTell(onFault, reason);
    }

    // Everything closes in this one call, each step by itself. Safe at any moment, and twice. `state` is already off or fault.
    function closeAll() {
        opening++;
        clearLimit();
        const lost = dropSound();
        const parts = open || {};
        open = null;
        if (parts.node) {
            parts.node.port.onmessage = null;
            earQuietly(() => parts.node.port.close());
            earQuietly(() => parts.node.disconnect());
        }
        if (parts.source) earQuietly(() => parts.source.disconnect());
        if (parts.stream) earStopStream(parts.stream);
        if (parts.ctx) earQuietly(() => parts.ctx.close());
        if (parts.detector) earQuietly(() => parts.detector.close());
        answerStart();
        if (lost) earTell(onLost, lost.rest);
    }

    // She is about to speak: deaf at once, but still open.
    function pause() {
        if (state === 'starting') deaf = true;
        if (state !== 'listening') return;
        state = 'paused';
        forget();
    }

    // ---- the sound
    function dropSound() {
        memory++;
        clean = true;
        waiting = [];
        return questions.drop();
    }

    function forget() {
        if (clean) return;
        const lost = dropSound();
        try {
            open.detector.reset();
        } catch (e) {
            fault(opening, 'voice-detector', e);
        }
        if (lost) earTell(onLost, lost.rest); // last: the page may close the ear from here
    }

    // One piece from the ear file: { samples, at }, `at` being when its first sound was heard (Date.now()).
    function hear({ samples, at }) {
        const now = Date.now();
        if (now < heardFrom) heardFrom = now; // the laptop's clock was set back
        if (state !== 'listening' || isMuted() || at < heardFrom) return; // the page was busy and this is old: it may be her own voice
        let hers;
        try {
            hers = blocked();
        } catch (e) {
            fault(opening, 'voice-detector', e); // better told than deaf
            return;
        }
        if (hers) {
            heardFrom = now;
            forget();
            return;
        }
        clean = false;
        const piece = { samples, answered: false, voice: false };
        waiting.push(piece);
        if (waiting.length * EAR_PIECE > EAR_PATIENCE_SECONDS * EAR_RATE) {
            fault(opening, 'voice-detector');
            return;
        }
        ask(piece, memory);
    }

    async function ask(piece, mine) {
        let voice;
        try {
            voice = await open.detector.judge(piece.samples);
        } catch (e) {
            if (mine === memory) fault(opening, 'voice-detector', e);
            return;
        }
        if (mine !== memory) return;
        piece.answered = true;
        piece.voice = Boolean(voice);
        while (waiting.length && waiting[0].answered) {
            const next = waiting.shift();
            questions.add(next.samples, next.voice); // this can call the page, which may pause or stop: `waiting` is then empty
        }
    }

    return { start, pause, stop, state: current, muted: isMuted };
}
