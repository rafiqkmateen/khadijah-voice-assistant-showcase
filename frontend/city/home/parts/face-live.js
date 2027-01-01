// Her live face, the page's side (Guide 17.64). Where the server makes pictures of her from her real words (services/face_live.py), they
// arrive as `face_frames` messages and are drawn here on a canvas in time with her voice, in place of the loop video of her face.
//   Which replies - only those whose first message says `face`; every other reply, a machine without the face software and any moment the
//                   pictures cannot keep up play the loop exactly as before. Nothing here runs unless the server asks for it.
//   The hold      - her voice for the reply's first piece waits until a few pictures are here (about half a second of them), so her mouth
//                   and her words start together; if they do not come within FL_HOLD_FIRST_MS she speaks and the loop plays.
//   The clock     - the audio clock (the page's AudioContext) says which picture is drawn: picture k of a piece is on screen k / 25 s
//                   after that piece's voice started, so the mouth cannot drift from the words however long the piece is.
//   Falling back  - FL_LATE_LIMIT pieces that ran out of pictures, or a piece the server says it could not finish, hand the rest of the reply to the loop.
// Reduced motion and the sphere look never use it. It uses kfBox, kfOn, kfOK and kfReduced, which bridge-mic.js gives it,
// and asks herLook (her-planet.js) which look she is wearing.

const FL_FPS = 25; // pictures a second the server makes
const FL_HOLD_FIRST = 14; // pictures waiting before a reply's first piece of voice starts (0.56 s of her face, a buffer against the card being shared)
const FL_HOLD_NEXT = 4; // ... before a later piece starts
const FL_HOLD_FIRST_MS = 2500; // the longest the first piece is held back (the card is shared with the voice making the next piece)
const FL_HOLD_NEXT_MS = 800; // ... a later piece
const FL_AHEAD = 10; // pictures decoded ahead of the one on screen
const FL_LATE_LIMIT = 3; // pieces that ran out of pictures before the loop takes over

let flCanvas = null;
let flCtx = null;
let flReply = null; // { id, mode: 'wait' | 'live' | 'loop', chunks: {index: piece}, late, now, painted }
let flShown = null; // the picture last painted
let flWantedSent = null; // what the server was last told about whether this page can use pictures of her

// Her face is what shows: not the sphere look, which her-planet.js holds.
function flFaceShows() {
    return kfOn && !(typeof herLook !== 'undefined' && herLook.wearing() !== 'face');
}

// The server is told whether this page can use live pictures (not in the sphere look, nor with reduced motion), so it does not make them for nothing.
function flWanted(on, force = false) {
    const want = !!on && !kfReduced.matches;
    if (!force && flWantedSent === want) return;
    if (wsSend({ type: 'face_wanted', on: want })) flWantedSent = want;
}

// A reply is about to be asked for: the server is told again what this page wants, worked out from the look itself and not from the
// last frame drawn (kfOn only changes inside the draw loop, which does not run in a hidden tab). So a wrong flag lasts at most one reply.
function flReplyStart() {
    flWanted(flFaceShows(), true);
}

// A new socket knows nothing: say again what this page wants.
function flResetWanted() {
    flWantedSent = null;
    flWanted(flFaceShows());
}
kfReduced.addEventListener('change', () => flWanted(flFaceShows()));

// The reply goes back to the loop video: tell the server to stop making pictures nobody will see.
function flGiveUp(r) {
    if (r.mode === 'loop') return;
    r.mode = 'loop';
    wsSend({ type: 'face_stop', id: r.id });
}

// The canvas that takes the video's place (the same class, so the same soft edge, size and fade).
function flInit() {
    if (flCanvas) return;
    flCanvas = document.createElement('canvas');
    flCanvas.className = 'kf-vid';
    flCanvas.hidden = true;
    flCanvas.setAttribute('aria-hidden', 'true');
    flCtx = flCanvas.getContext('2d');
    flCanvas.style.opacity = kfVid.style.opacity; // the face's brightness and gray as they stand now
    flCanvas.style.filter = kfVid.style.filter;
    kfBox.append(flCanvas);
}

function flBlob(b64) {
    const bin = atob(b64);
    const bytes = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
    return new Blob([bytes], { type: 'image/webp' });
}

function flPiece(r, index) {
    return (
        r.chunks[index] ||
        (r.chunks[index] = {
            blobs: [],
            bitmaps: new Map(),
            pending: new Set(),
            count: 0,
            done: false,
            ok: true,
            total: 0,
            t0: null,
            late: false
        })
    );
}

// A reply whose first message said `face`: pictures are coming. Called before the voice is queued.
function flBegin(id) {
    flEnd();
    if (!flFaceShows() || !kfOK() || kfReduced.matches) {
        wsSend({ type: 'face_stop', id }); // the sphere look, no face video, or reduced motion: the loop's rules stand, and the server stops making pictures
        return;
    }
    flInit();
    flReply = { id, mode: 'wait', chunks: {}, late: 0, now: null, painted: false };
}

// The reply is over, cancelled or replaced: the canvas goes, the loop video's resting picture shows again.
function flEnd() {
    const r = flReply;
    flReply = null;
    flShown = null;
    if (flCanvas) flCanvas.hidden = true;
    if (typeof kfVid !== 'undefined' && kfVid) kfVid.style.visibility = ''; // the loop's resting picture shows at once, not at the next frame
    if (!r) return;
    for (const c of Object.values(r.chunks)) {
        for (const b of c.bitmaps.values()) b.close();
        c.bitmaps.clear();
        c.blobs = [];
        c.released = true;
    }
}

function flFrames(data) {
    const r = flReply;
    if (!r || r.id !== data.id || r.mode === 'loop') return;
    const c = flPiece(r, data.chunk);
    if (Array.isArray(data.frames)) {
        data.frames.forEach((b64, i) => {
            c.blobs[data.first + i] = flBlob(b64);
        });
        c.count += data.frames.length;
    }
    if (data.last) {
        c.done = true;
        c.ok = !!data.ok;
        c.total = data.total || c.count;
        if (!c.ok) flGiveUp(r); // the server could not finish this piece: the loop takes the rest
    }
}
WS_HANDLERS.face_frames = flFrames;

// audio-player.js asks before it starts a piece of voice: a promise that resolves when enough pictures are here (or time is up), or null
// when this piece is not part of a live reply and starts at once.
function flHold(index) {
    const r = flReply;
    if (!r || r.mode === 'loop' || index === null || index === undefined) return null;
    const need = index === 0 ? FL_HOLD_FIRST : FL_HOLD_NEXT;
    const limit = index === 0 ? FL_HOLD_FIRST_MS : FL_HOLD_NEXT_MS;
    return new Promise(resolve => {
        const began = performance.now();
        const check = () => {
            if (flReply !== r || r.mode === 'loop') return resolve();
            const c = r.chunks[index];
            if (c) for (let j = 0; j <= FL_AHEAD; j++) flWant(c, j); // decode the first pictures now, so the first one is ready the moment the voice starts
            if (c && (c.count >= need || c.done)) return resolve();
            if (performance.now() - began > limit) {
                if (index === 0) flGiveUp(r); // nothing came in time: she speaks, the loop plays
                return resolve();
            }
            setTimeout(check, 25);
        };
        check();
    });
}

// audio-player.js: a piece of voice has just started at audio-clock time `t` and lasts `duration` seconds.
function flAudioStarted(index, t, duration) {
    const r = flReply;
    if (!r || r.mode === 'loop' || index === null || index === undefined) return;
    const c = flPiece(r, index);
    c.t0 = t;
    c.duration = duration;
    if (r.now !== null && r.now !== index) {
        const before = r.chunks[r.now]; // the piece that just ended: its pictures are done with
        if (before) {
            for (const b of before.bitmaps.values()) b.close();
            before.bitmaps.clear();
            before.blobs = [];
            before.released = true;
        }
    }
    r.now = index;
    if (r.mode === 'wait') r.mode = 'live';
}

// True while pictures are expected or showing: the loop video must not start meanwhile.
function flBusy() {
    return !!flReply && flReply.mode !== 'loop';
}

function flWant(c, j) {
    if (j < 0 || c.bitmaps.has(j) || c.pending.has(j) || !c.blobs[j]) return;
    c.pending.add(j);
    createImageBitmap(c.blobs[j])
        .then(b => {
            c.pending.delete(j);
            if (c.released) b.close();
            else c.bitmaps.set(j, b);
        })
        .catch(() => c.pending.delete(j));
}

// Called every frame by kfStep() while a live reply is on: draws the picture the audio clock calls for. True while the canvas is showing her.
function flStep() {
    const r = flReply;
    if (!r || r.mode !== 'live' || r.now === null) {
        if (flCanvas) flCanvas.hidden = true; // waiting for the voice to start, or handed back to the loop: the video shows
        return false;
    }
    const c = r.chunks[r.now];
    if (!c || c.t0 === null) return false;
    const ctx = getAudioCtx();
    const heard = ctx.currentTime - (ctx.outputLatency || ctx.baseLatency || 0) - c.t0; // what is being heard now, in seconds into this piece
    const k = Math.floor(Math.max(0, heard) * FL_FPS);
    for (let j = k; j <= k + FL_AHEAD; j++) flWant(c, j);
    let picture = null;
    for (let j = Math.min(k, (c.done ? c.total : c.count) - 1); j >= Math.max(0, k - 6) && !picture; j--)
        picture = c.bitmaps.get(j) || null;
    if (picture && picture !== flShown) {
        if (flCanvas.width !== picture.width || flCanvas.height !== picture.height) {
            flCanvas.width = picture.width;
            flCanvas.height = picture.height;
        }
        flCtx.clearRect(0, 0, flCanvas.width, flCanvas.height);
        flCtx.drawImage(picture, 0, 0);
        flShown = picture;
        r.painted = true;
    }
    if (!c.done && k >= c.count && !c.late) {
        c.late = true; // the picture for this moment has not arrived: hold the last one; FL_LATE_LIMIT times in a reply and the loop takes over
        if (++r.late >= FL_LATE_LIMIT) flGiveUp(r);
    }
    for (const [j, b] of c.bitmaps) {
        if (j < k - 2) {
            b.close();
            c.bitmaps.delete(j);
            c.blobs[j] = null;
        }
    }
    const showing = r.mode === 'live' && r.painted;
    flCanvas.hidden = !showing;
    return showing;
}

// flLook() removed with the old home page, 2026-11-19; the code is in git before the commit that removed it.
