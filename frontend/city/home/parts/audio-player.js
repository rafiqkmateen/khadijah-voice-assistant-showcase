// Reply audio. Each TTS chunk is decoded fully before it plays (a fresh HTMLAudioElement had a cold-start delay).
// Owns: the chunk queue and everything that plays it. The page's AudioContext comes from sound-meter.js (getAudioCtx).

let audioQueue = [];
let currentSource = null;
let isPlaying = false;
let moreAudioExpected = false; // the server marked the last chunk it sent more:true, so the next one is still being made
let playGen = 0; // bumped by every cancel; a decode that resolves for an older generation is dropped

function stopCurrentAudio() {
    if (currentSource) {
        currentSource.onended = null;
        try {
            currentSource.stop();
        } catch (e) {
            /* already stopped */
        }
        currentSource = null;
    }
}

// Drops everything queued or playing and invalidates any decode still in flight.
function clearAudio() {
    playGen++;
    audioQueue = [];
    stopCurrentAudio();
    isPlaying = false;
    moreAudioExpected = false;
    if (typeof flEnd === 'function') flEnd(); // face-live.js: the live pictures of a cancelled reply go
}

// `chunk` is the number of this piece of the reply when the server is sending her live face (face-live.js), else undefined.
function queueAudio(base64Audio, chunk) {
    audioQueue.push({ b64: base64Audio, chunk: chunk === undefined ? null : chunk });
    if (!isPlaying) playNext();
}

// The reply is over: her state goes back to listening and the mic re-arms after a beat.
function finishPlayback() {
    isPlaying = false;
    currentSource = null;
    if (typeof flEnd === 'function') flEnd();
    listenBlockedUntil = Date.now() + 600; // the tail of her voice and the room's echo must not be taken as speech
    setStatus('');
    setOrbState('listening');
    setTimeout(startListening, MIC_REARM_MS);
}

function playNext() { // starts the next queued chunk, or ends the reply when none is left
    if (!audioQueue.length) {
        // An empty queue between two chunks is a pause while the next one is made, not the end of the reply: keep the
        // her state on speaking and the mic off. isPlaying is false so the arriving chunk starts playback through queueAudio().
        if (moreAudioExpected && activeReplyId !== null) {
            isPlaying = false;
            currentSource = null;
            updateCoreStatus(); // the pill leaves TALKING
            return;
        }
        finishPlayback();
        return;
    }
    isPlaying = true;
    setOrbState('speaking');
    setStatus('');
    stopListening(); // speech-input.js; also while her ear is still opening

    const { b64, chunk } = audioQueue.shift();
    let bytes;
    try {
        bytes = Uint8Array.from(atob(b64), c => c.charCodeAt(0));
    } catch (err) {
        // atob throws on bad base64. Left uncaught, isPlaying stayed true with nothing playing and her state and the mic never recovered.
        console.warn('Audio chunk is not valid base64:', err && err.message);
        playNext();
        return;
    }
    const ctx = getAudioCtx();
    const gen = playGen;
    ctx.decodeAudioData(bytes.buffer)
        .then(buffer => {
            if (gen !== playGen) return; // cancelled while decoding: don't start a second chain
            const start = () => {
                if (gen !== playGen) return; // cancelled while the voice was held for her face
                const source = ctx.createBufferSource();
                source.buffer = buffer;
                source.connect(ctx.destination);
                currentSource = source;
                source.onended = () => {
                    if (currentSource === source) currentSource = null;
                    playNext();
                };
                source.start(0);
                if (typeof flAudioStarted === 'function') flAudioStarted(chunk, ctx.currentTime, buffer.duration);
            };
            // Her live face (face-live.js) holds the voice for the first fraction of a second so her mouth starts with her words.
            const held = typeof flHold === 'function' ? flHold(chunk) : null;
            if (held) held.then(start);
            else start();
        })
        .catch(err => {
            if (gen !== playGen) return;
            console.warn('Audio decode failed:', err && err.message);
            playNext();
        });
}
