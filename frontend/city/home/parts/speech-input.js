// The microphone: when her ear listens, each question on its way to Whisper, the Mic button and the M / Escape keys, and the mic's
// loudness meter (micLevel()).
// Owns: micOn, isListening, her ear (micEar, made by mic-ear.js), the clips on their way to Whisper, and the meter.
// Her ear notices when he speaks and cuts each question into one clip. Which language was spoken is not decided here: the clip goes to
// Whisper (POST /api/stt), which hears any language, and its words are what she gets. Without Whisper she cannot hear; typing works.

const SILENCE_DELAY_MS = 2000; // this much quiet ends a question
const STOP_COOLDOWN_MS = 1000;
const CLIP_TIMEOUT_MS = 50000; // Whisper runs on the CPU; longer than the server's own limit (MIC_TIMEOUT_SECONDS in routes/stt.py)
const COULD_NOT_HEAR = 'I could not hear that. Say it again, or type it.';
const LISTENING_OFF = 'I could not hear that: listening is switched off in my settings file.'; // mic_whisper is on no page
const LISTENING_OFF_NOTE = 'speech to text is switched off'; // routes/stt.py, word for word
// Of a question of more than one part. A line shows only when bridge-mic.js knows how it begins (SHOWN_LINES).
const TALK_LOST = 'I could not hear all you said, so I sent none of it. Say it again, or type it.';
const REST_LOST = 'I could not hear the rest of what you said. Say it again, or type it.'; // the limit had ended the question before it
const MORE_LOST = 'I could not hear several things you said, so I sent none of them. Say them again, or type them.'; // close together
const CARD_LOST = 'The card cut you off, so say it again or type it.';
const TALK_FULL = `That was ${EAR_LONGEST_MINUTES} minutes, so I am asking it now. The rest is a new question.`;

const LINE_READ_MS = 3000; // a line about a loss that something covered sooner than this was not read
const CARD_NAME_MS = 1500; // how long a card's name stays before such a line
const LINE_GONE_MS = 13000; // by then City's reply() has faded any line (app-click-and-talk.js)

const micToggle = must('mic-toggle');
const micLabel = must('mic-label');

// The red Mic off state is the owner's manual mute (Guide 17.27): the mic starts off on every load and only a deliberate click
// or the M key turns it on. Nothing else, including a probe or a test, may call setMic(true).
let micOn = false;
let isListening = false;
let micMuted = false; // he was told that the microphone is muted
let micGen = 0; // raised by every closing: a microphone stream that arrives for an older opening gets no meter
let listenBlockedUntil = 0;
let clipQueue = Promise.resolve(); // the clips on their way to Whisper, one at a time
let clipsTakenBack = 0; // raised by every mic off: a question still with Whisper then is not asked, even with the mic on again
let talk = null; // the question he is still in, once a part of it is out (newTalk). Only her ear ends it
let full = null; // the last question that the limit ended; what he says on is the rest of it
let untold = ''; // the line about a lost question that he has not seen yet
let untoldSince = 0;
let untoldWaits = false; // something was typed or written since that question: the line waits for the answer on its way
let untoldTimer = 0;
let told = ''; // the last such line that was written, and when
let toldAt = 0;
let readUntil = 0; // an answer that is only written is still being read
let typings = 0; // raised by his typing and by mic off: a loss from before it is not told any more
let written = 0; // counts her lines, to know whether one came since a question ended

const micEar = createMicEar({
    openStream: openMicStream,
    silenceMs: SILENCE_DELAY_MS,
    blocked: () => replySpeaking() || Date.now() < listenBlockedUntil, // her own voice coming back through the mic is not speech
    onVoice() {},
    onQuiet: sendClip,
    onLost: talkCut,
    onFault: micTrouble,
    onChange: micChanged
});

// True while her own voice is coming out of the speakers: the mic must not listen then, or it hears her and answers itself.
function replySpeaking() {
    return orbState === 'speaking' || isPlaying || audioQueue.length > 0;
}

// ---- The clip: what was said, in whatever language ----
// Voice always goes to Khadijah, even with a WhatsApp card open: a reply is typed in the card's own box (bridge-whatsapp.js),
// so ambient speech or a TV can never message a contact. The sends go one after another, so two sentences arrive in order.
// A long question comes in parts (mic-ear.js); their words are joined and asked as one, and if a part fails none of it is.
// When an early part has failed, what he says on after the limit belongs to that lost question: it is not asked by itself.
function sendClip(clip, more, limit, rest) {
    const it = talk || newTalk(rest ? full : null);
    talk = more ? it : null;
    if (limit) full = it;
    if (it.mine !== clipsTakenBack) return; // taken back half way: no THINKING either
    if (clip) it.parts++;
    it.since = typings + written;
    if (!more && !broken(it.restOf)) {
        setOrbState('thinking');
        setStatus(limit && !it.trouble && it.texts.some(Boolean) ? TALK_FULL : `${assistantName} is thinking...`);
    }
    inTurn(() => deliverClip(clip, it, !more));
}

// texts: Whisper's words, one for each part it wrote out. trouble: the line about a part that failed. early: that part was not the last.
function newTalk(restOf) {
    return { texts: [], trouble: '', early: false, parts: 0, since: 0, mine: clipsTakenBack, restOf };
}

function broken(it) {
    return Boolean(it) && (it.early || broken(it.restOf));
}

function inTurn(step) {
    clipQueue = clipQueue.then(step).catch(() => {}); // one failed send never blocks the next
}

// No language is sent: Whisper works it out. No words means it heard no speech.
async function deliverClip(clip, it, last) {
    // never micOn here: it may come back, and a part in the middle would be missing
    if (clip && !it.trouble && !broken(it.restOf) && it.mine === clipsTakenBack) {
        try {
            const r = await api('/api/stt', { method: 'POST', body: clip, contentType: clip.type, timeoutMs: CLIP_TIMEOUT_MS });
            it.texts.push(String(r.text || '').trim());
        } catch (e) {
            const note = e && e.body && e.body.note; // Whisper is off, failed or too slow
            it.trouble = note === LISTENING_OFF_NOTE ? LISTENING_OFF : last && !it.texts.length ? COULD_NOT_HEAR : TALK_LOST;
            it.early = !last;
        }
    }
    if (!last || it.mine !== clipsTakenBack || pagePaused) return;
    const text = it.trouble ? '' : it.texts.filter(Boolean).join(' ');
    if (!micOn) { // the microphone failed meanwhile
        if (it.trouble || text) lose(it.trouble || TALK_LOST, it.since === typings + written);
        return;
    }
    if (text) {
        sendUserText(text);
        return;
    }
    if (!replySpeaking() && activeReplyId === null) {
        setOrbState('listening');
        setStatus('');
    }
    if (it.trouble) lose(it.trouble, it.since === typings + written);
}

// ---- A question that is lost ----
// Her ear threw the rest of a long one away. One he took back himself, or a card did, is dealt with in clearPendingSpeech().
// Noise is no loss: it is told unless Whisper wrote out every part that was out and found no words. The part he was in is not known, as with a
// question of under 30 seconds. After the limit, with no part of the rest out, the question before it decides.
function talkCut(rest) {
    const it = talk || full;
    const toldAlready = talk ? talk.restOf : full;
    const mine = typings;
    if (!it || it.mine !== clipsTakenBack) {
        talk = null;
        return;
    }
    if (talk) talk.mine = null; // its parts still waiting are not written out
    talk = null;
    inTurn(() => { // after the part that is with Whisper now
        if (mine !== typings || (rest && broken(toldAlready))) return;
        if (it.texts.length < it.parts || it.texts.some(Boolean)) lose(rest ? REST_LOST : TALK_LOST);
    });
}

// `now`, for a question he had ended: true when nothing was typed or written since, so he is waiting for this; else false.
// Then it is told at once, also over an answer that was written before he asked on.
function lose(line, now) {
    const other = untold || (Date.now() - toldAt < LINE_READ_MS ? told : '');
    if (!untold) {
        untoldSince = Date.now();
        untoldWaits = false;
    }
    if (now === false) untoldWaits = true;
    untold = !other ? line : line === LISTENING_OFF || other === LISTENING_OFF ? LISTENING_OFF : MORE_LOST;
    if (now && !linkDown && isListening) writeUntold();
    else tellUntold();
}

function writeUntold() {
    if (!untold) return;
    setStatus(untold);
    told = untold;
    toldAt = Date.now();
    untold = '';
}

// Looks again until the line can be told. Never with her program gone (the browser's own voice would say it aloud), nor while an answer
// is on its way, is spoken or is being read. When she does not come to listen, it is told all the same.
function tellUntold() {
    clearTimeout(untoldTimer);
    if (!untold || pagePaused) return;
    const now = Date.now();
    const free = !linkDown && activeReplyId === null && !replySpeaking() && now >= readUntil;
    if (free && (isListening || now - untoldSince >= LINE_GONE_MS)) writeUntold();
    else untoldTimer = setTimeout(tellUntold, 500);
}

// bridge-mic.js: her line now shows an answer or, with `cardName`, the name of a card. A line about a loss that it covered at once is
// told again after it.
function lineWritten(cardName) {
    written++;
    readUntil = Date.now() + (cardName ? CARD_NAME_MS : LINE_GONE_MS);
    if (untold || !told || Date.now() - toldAt >= LINE_READ_MS) return;
    untold = told;
    tellUntold();
}

function forgetLosses() {
    typings++;
    untold = told = '';
}

// ---- Listening ----
// The half-spoken question goes, and she listens on. Typing and Escape are his own act, so nothing is said of it. When a card he opens
// does it to a long one (byCard), she says so, but only if Whisper found words in a part that was out.
function clearPendingSpeech(byCard) {
    const it = talk;
    if (it) {
        const mine = typings;
        if (byCard && it.mine === clipsTakenBack) {
            inTurn(() => { // after the part that is with Whisper now
                if (mine === typings && it.texts.some(Boolean)) lose(CARD_LOST);
            });
        }
        it.mine = null; // her ear ends it, now or when its sound wakes, so `talk` stays until then
    }
    full = null;
    // Typing also makes an older loss pointless. Only then is a new reply on its way at the end of this call: Escape and the link opening
    // come here too, and leave none.
    if (!byCard) queueMicrotask(() => activeReplyId !== null && forgetLosses());
    if (isListening) micEar.start();
}

function startListening() {
    if (pagePaused || linkDown || !micOn || isListening) return; // listening: starting again would throw his half question away
    if (replySpeaking()) {
        micEar.start(); // turned on while she speaks: open, but deaf until audio-player.js (finishPlayback) calls this again
        micEar.pause();
        return;
    }
    const wait = listenBlockedUntil - Date.now();
    if (wait > 0) {
        setTimeout(startListening, wait);
        return;
    }
    micEar.start().then(nowListening);
}

function nowListening() {
    if (isListening || micEar.state() !== 'listening' || replySpeaking()) return;
    setListening(true);
    if (activeReplyId === null) setOrbState('listening'); // else she is still thinking
    if (!untoldWaits && Date.now() >= readUntil) writeUntold(); // at once, also while she thinks of an earlier question
    else tellUntold();
}

// Her listening stops, with the microphone still open, and nothing here can fail: an error thrown in the middle of a reply left her
// silent and the mic never came back.
function stopListening() {
    micEar.pause(); // it forgets the sound so far, so a half-heard word of her own voice is never sent
    readUntil = 0; // her voice says her answer, or he stopped it
    setListening(false);
}

// Escape: stops a reply the server is still sending, and also one whose last piece has already arrived and is still playing
// (cancelReply() empties the audio either way, and tells the server only while the reply is still active).
function interruptReply() {
    if (activeReplyId === null && !replySpeaking()) return;
    cancelReply();
    stopListening();
    listenBlockedUntil = Date.now() + STOP_COOLDOWN_MS;
    setOrbState('idle');
    setStatus('');
    setTimeout(startListening, STOP_COOLDOWN_MS);
}

function setListening(v) {
    isListening = v;
}

// True only while her ear takes sound: not while it opens or is muted, nor while it is deaf to her own voice and the moment after it.
function micHearing() {
    return micOn && micEar.state() === 'listening';
}

// ---- What her ear tells ----
// The microphone was muted or unmuted, or the browser put the sound to sleep or woke it.
function micChanged() {
    if (micEar.muted() !== micMuted) setMicMuted(!micMuted);
    if (micEar.state() === 'listening') nowListening();
    else setListening(false);
}

function setMicMuted(v) {
    micMuted = v;
    if (v) sayMicTrouble('muted');
}

// The microphone was refused or lost, or the voice detector was. Not setMic(false): that would cut the reply she is speaking.
function micTrouble(reason) {
    switchMic(false);
    if (!replySpeaking() && activeReplyId === null) setOrbState('idle');
    sayMicTrouble(reason);
}

// What he is told for each reason of her ear (mic-ear.js), and for a muted microphone. Short: the event line shows each one whole.
const MIC_TROUBLE = new Map([
    ['not-allowed', 'Microphone blocked. Allow it, press M.'],
    ['audio-capture', 'No free microphone. Press M to retry.'],
    ['voice-detector', 'My hearing stopped. Press M.'],
    ['muted', 'Microphone muted. Unmute it to go on.']
]);

function sayMicTrouble(why) {
    const reason = MIC_TROUBLE.has(why) ? why : 'voice-detector'; // one not known here: she has stopped hearing him
    const words = MIC_TROUBLE.get(reason);
    setStatus(words, reason); // the reason goes by itself, so no wording can switch off the red MIC mark (bridge-mic.js)
    // queued after the event row's own "Mic off", so it is the newest line
    if (typeof shLogEvent === 'function') queueMicrotask(() => shLogEvent(words));
}

// ---- The mic meter ----
// The one microphone stream is her ear's, which also stops it; the meter only looks at how loud it is (never to the speakers).
let micMeter = null; // { source, an, wave } while open

async function openMicStream() {
    const mine = micGen;
    const stream = await earOpenMic();
    if (mine === micGen) openMicMeter(stream);
    return stream;
}

function openMicMeter(stream) {
    try {
        const ctx = getAudioCtx();
        const m = makeMeter(ctx);
        m.source = ctx.createMediaStreamSource(stream);
        m.source.connect(m.an);
        micMeter = m;
    } catch (e) {
        /* no meter: it reads 0, and must never look like a refused microphone */
    }
}

// How loud the room is at the mic right now (0 to 1); 0 with the mic off or no meter.
function micLevel() {
    return micMeter ? meterLevel(micMeter) : 0;
}

// ---- On and off ----
// Everything of the microphone closes at once: the mic goes off, or the chat link is down (micOn then stays as it is).
function closeEar() {
    micGen++;
    micEar.stop();
    if (micMeter) micMeter.source.disconnect();
    micMeter = null;
    if (micMuted) setMicMuted(false); // a closed microphone cannot say that it is unmuted
    setListening(false);
}

function switchMic(on) {
    micOn = on;
    if (!on) closeEar();
    updateCoreStatus(); // STANDBY / LISTENING follows it
    micLabel.textContent = on ? 'Mic on' : 'Mic off';
    micToggle.classList.toggle('off', !on);
    micToggle.setAttribute('aria-pressed', String(on));
}

// byHand: the person pressed the Mic button or M (not a mic failure)
function setMic(on, byHand = false) {
    if (pagePaused) return;
    if (!on) clipsTakenBack++; // before the ear closes
    switchMic(on);
    setStatus('');
    if (on) {
        startListening();
        return;
    }
    forgetLosses(); // after the ear closed: his own act, so nothing is told
    cancelReply();
    if (byHand && typeof closeCard === 'function') closeCard(); // like Escape: mic off by hand also closes the open card (R-MIC-12)
    setOrbState('idle');
}

micToggle.addEventListener('click', () => {
    getAudioCtx();
    setMic(!micOn, true);
});
document.addEventListener('keydown', e => {
    if (e.key === 'Escape') {
        interruptReply();
        waClose();
    }
    if (isTypingTarget(e.target)) return; // the debate card has a textarea, not only inputs
    if ((e.key === 'm' || e.key === 'M') && !e.ctrlKey && !e.altKey && !e.metaKey && !e.repeat) {
        setMic(!micOn, true);
    }
});
