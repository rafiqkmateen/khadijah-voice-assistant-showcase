// The page's one AudioContext and the sound meter the mic uses (speech-input.js): loudness.
// Owns: audioCtx, getAudioCtx(), makeMeter(), meterLevel() and METER_FFT.

let audioCtx = null;

// AudioContext.resume() only succeeds after a real user gesture, so every gesture calls this.
function getAudioCtx() {
    if (!audioCtx) {
        audioCtx = new (window.AudioContext || window.webkitAudioContext)();
    }
    if (audioCtx.state === 'suspended') {
        audioCtx.resume().catch(() => {});
    }
    return audioCtx;
}
['click', 'touchstart', 'keydown'].forEach(ev => document.addEventListener(ev, () => getAudioCtx()));

// ---- The sound meter: the mic's analyser (speech-input.js). It feeds Khadijah's planet.
const METER_FFT = 1024; // the analyser's window: 1024 samples of the raw waveform, which the loudness reads

function makeMeter(ctx) {
    const an = ctx.createAnalyser();
    an.fftSize = METER_FFT;
    return { an, wave: new Uint8Array(an.fftSize) };
}

// Loudness 0 to 1: the waveform's RMS, scaled so ordinary speech reaches the top.
function meterLevel(m) {
    m.an.getByteTimeDomainData(m.wave);
    let sum = 0;
    for (let i = 0; i < m.wave.length; i++) {
        const x = (m.wave[i] - 128) / 128;
        sum += x * x;
    }
    return Math.min(1, Math.sqrt(sum / m.wave.length) * 5);
}
