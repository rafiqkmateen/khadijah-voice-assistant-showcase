// WhatsApp bridge for the assistant, built on Baileys (talks to WhatsApp directly; no browser).
// Incoming 1:1 text is POSTed to the server's /wa/incoming; POST /send (loopback + shared token) sends text.
// First run: open the /qr?token=... URL printed by the server and scan it with WhatsApp > Linked devices > Link a device.
//
// Hardened 09-OCT-26 (review row 7): crash-proof connect + process handlers (#12), forward timeout/res.ok/retry
// queue (#13), reconnect backoff + loggedOut exit (#61), group/status/newsletter filter (#62), wrapped-message
// normalisation + captions (#63), pino at warn level (#64), anchored auth_state + creds backup + POST /shutdown (#65),
// /qr Host + token check + auto-refresh (#66), /send timeout + requestId dedupe + proper status codes (#67, #106),
// log stream with 1 MB roll (#74), body as Buffer chunks + 413 + env-driven port/limit (#116).
import fs from 'node:fs';
import path from 'node:path';
import http from 'node:http';
import crypto from 'node:crypto';
import { Writable } from 'node:stream';
import { fileURLToPath } from 'node:url';
import makeWASocket, { useMultiFileAuthState, DisconnectReason, fetchLatestBaileysVersion, normalizeMessageContent, downloadMediaMessage } from '@whiskeysockets/baileys';
import pino from 'pino';
import QRCode from 'qrcode';
import { makeSeen } from './seen.mjs';
import { SEND_TIMEOUT_MS, withTimeout } from './timeout.mjs';

const DIR = path.dirname(fileURLToPath(import.meta.url));
const TOKEN = process.env.ASSISTANT_WA_TOKEN;
const PORT = parseInt(process.env.ASSISTANT_WA_PORT || '3101', 10);
const ASSISTANT = process.env.ASSISTANT_URL || 'http://127.0.0.1:8340';
const MAX_CHARS = parseInt(process.env.ASSISTANT_WA_MAX_CHARS || '1000', 10);
const LOG_LEVEL = process.env.ASSISTANT_WA_LOG_LEVEL || 'warn';
const AUTH_DIR = path.join(DIR, 'auth_state');
const LOG_PATH = path.join(DIR, 'bridge.log');
const LOG_ROLL_BYTES = 1024 * 1024;
const MAX_BODY_BYTES = Math.max(65536, MAX_CHARS * 12 + 4096);  // a character may arrive as 12 bytes
const FORWARD_TIMEOUT_MS = 5000;
const FORWARD_TIMEOUT_AUDIO_MS = 15000;           // per-attempt timeout when the payload carries a voice note
const FORWARD_RETRY_MS = [2000, 5000, 10000];     // 3 tries
const FORWARD_QUEUE_MAX = 200;
const VOICE_ON = process.env.ASSISTANT_WA_VOICE !== '0';  // the server turns it off with wa_voice_transcribe: false
const VOICE_MAX_SECONDS = parseInt(process.env.ASSISTANT_WA_VOICE_MAX_SECONDS || '300', 10);       // longer voice notes are forwarded as text only
const VOICE_MAX_BYTES = parseInt(process.env.ASSISTANT_WA_VOICE_MAX_BYTES || '6000000', 10);       // larger voice notes are forwarded as text only
const VOICE_DOWNLOAD_TIMEOUT_MS = 20000;
const VOICE_QUEUE_MAX = 3;                        // audio is attached only while fewer messages than this are waiting (memory)
const SEND_CACHE_MAX = 50;                        // SEND_TIMEOUT_MS and withTimeout live in timeout.mjs
const RECONNECT_MIN_MS = 3000;
const RECONNECT_MAX_MS = 5 * 60 * 1000;
const CREDS_BACKUP_MS = 10 * 60 * 1000;
const ALLOWED_HOSTS = new Set([`127.0.0.1:${PORT}`, `localhost:${PORT}`, `[::1]:${PORT}`]);
// Exit codes the Python watchdog must NOT restart on (restarting cannot fix them).
const EXIT_LOGGED_OUT = 2, EXIT_REPLACED = 3, EXIT_BAD_SESSION = 4;

if (!TOKEN) { console.error('ASSISTANT_WA_TOKEN missing; refusing to start.'); process.exit(1); }

// ---------------------------------------------------------------- log: console + bridge.log (async stream, rolls at 1 MB)
let logStream = null, logBytes = 0, logHeld = null;  // logHeld: lines waiting while the log rolls
function openLog() {
    try { logBytes = fs.existsSync(LOG_PATH) ? fs.statSync(LOG_PATH).size : 0; } catch { logBytes = 0; }
    logStream = fs.createWriteStream(LOG_PATH, { flags: 'a' });
    logStream.on('error', () => { logStream = null; });
}
function writeRaw(s) {
    if (logHeld) { logHeld.push(s); return; }
    if (!logStream) return;
    if (logBytes + s.length > LOG_ROLL_BYTES) {
        const old = logStream; logStream = null;
        logHeld = [s];
        old.end(() => {
            try { fs.renameSync(LOG_PATH, LOG_PATH + '.1'); } catch {}
            openLog();
            const held = logHeld.join(''); logHeld = null;
            if (logStream) { logStream.write(held); logBytes = held.length; }
        });
        return;
    }
    logStream.write(s);
    logBytes += s.length;
}
function log(line) {
    const s = `${new Date().toISOString()} [baileys] ${line}`;
    console.log(s);
    writeRaw(s + '\n');
}
openLog();
// Baileys' own warnings/errors (bad MAC, session errors, rate limits, failed sends) go to the same file; bodies redacted.
const baileysLogger = pino({
    level: LOG_LEVEL,
    redact: { paths: ['message', '*.message', 'messages', '*.messages', 'msg.message'], censor: '[redacted]' },
}, new Writable({ write(chunk, _enc, cb) { writeRaw(chunk.toString()); cb(); } }));

// ---------------------------------------------------------------- process-level safety (#12)
let shuttingDown = false;
process.on('unhandledRejection', (e) => { log(`FATAL unhandledRejection: ${e?.stack || e}`); exit(1); });
process.on('uncaughtException', (e) => { log(`FATAL uncaughtException: ${e?.stack || e}`); exit(1); });
process.on('SIGINT', () => shutdown('SIGINT'));
process.on('SIGTERM', () => shutdown('SIGTERM'));

function exit(code) {
    shuttingDown = true;
    const done = () => process.exit(code);
    if (logStream) { const s = logStream; logStream = null; s.end(done); setTimeout(done, 500).unref(); }
    else done();
}

async function shutdown(reason, code = 0) {
    if (shuttingDown) return;
    shuttingDown = true;
    log(`shutting down (${reason})`);
    backupCreds();
    try { server.close(); } catch {}
    try { if (sock) { sock.ev.removeAllListeners('connection.update'); sock.end(undefined); } } catch {}
    await new Promise(r => setTimeout(r, 300));
    exit(code);
}

// ---------------------------------------------------------------- helpers
function tokenOk(given) {
    if (typeof given !== 'string') return false;
    const a = Buffer.from(given), b = Buffer.from(TOKEN);
    return a.length === b.length && crypto.timingSafeEqual(a, b);
}
function hostOk(req) {
    return ALLOWED_HOSTS.has(String(req.headers.host || '').toLowerCase());
}
function clip(text, n) {          // code-point slice (never splits a surrogate pair)
    return Array.from(String(text)).slice(0, n).join('');
}
function sleep(ms) { return new Promise(r => setTimeout(r, ms)); }
function json(res, code, obj) {
    res.writeHead(code, { 'content-type': 'application/json' });
    res.end(JSON.stringify(obj));
}
function backupCreds() {
    try {
        const src = path.join(AUTH_DIR, 'creds.json');
        if (fs.existsSync(src)) {
            JSON.parse(fs.readFileSync(src, 'utf8'));          // only back up a parseable file
            fs.copyFileSync(src, src + '.bak');
        }
    } catch (e) { log(`creds backup skipped: ${e.message}`); }
}
function restoreCredsIfCorrupt() {
    const src = path.join(AUTH_DIR, 'creds.json'), bak = src + '.bak';
    if (!fs.existsSync(src)) return;
    try { JSON.parse(fs.readFileSync(src, 'utf8')); return; } catch {}
    if (fs.existsSync(bak)) {
        try { fs.copyFileSync(bak, src); log('creds.json was corrupt; restored from creds.json.bak'); } catch (e) { log(`creds restore failed: ${e.message}`); }
    } else {
        log('creds.json is corrupt and no backup exists; pair again by scanning the new code at /wa/pair');
    }
}

// ---------------------------------------------------------------- inbound forward queue (#13)
const forwardQueue = [];
let draining = false;
function enqueueForward(payload) {
    if (forwardQueue.length >= FORWARD_QUEUE_MAX) { forwardQueue.shift(); log('forward queue full; oldest dropped'); }
    forwardQueue.push(payload);
    if (!draining) drain();
}
async function drain() {
    draining = true;
    while (forwardQueue.length) {
        // Taken off the queue before the first try: the "queue full" drop in enqueueForward() shifts the head, which
        // would otherwise remove the message being delivered and make this loop discard a newer one instead.
        const payload = forwardQueue.shift();
        let delivered = false;
        for (let attempt = 0; attempt < FORWARD_RETRY_MS.length && !delivered; attempt++) {
            if (payload.audio && attempt === FORWARD_RETRY_MS.length - 1) {  // last try: the text alone still gets through
                delete payload.audio; delete payload.audioMime; delete payload.audioSeconds;
                log('voice note forwarded without its audio on the last try');
            }
            try {
                const res = await fetch(`${ASSISTANT}/wa/incoming`, {
                    method: 'POST',
                    headers: { 'content-type': 'application/json', 'x-assistant-token': TOKEN },
                    body: JSON.stringify(payload),
                    signal: AbortSignal.timeout(payload.audio ? FORWARD_TIMEOUT_AUDIO_MS : FORWARD_TIMEOUT_MS),
                });
                if (res.ok) delivered = true;
                else log(`incoming forward: server answered ${res.status} (attempt ${attempt + 1})`);
            } catch (err) {
                log(`incoming forward error: ${err.name}: ${err.message} (attempt ${attempt + 1})`);
            }
            if (!delivered) await sleep(FORWARD_RETRY_MS[attempt]);
        }
        if (!delivered) log(`incoming message from ${payload.chatId} dropped after ${FORWARD_RETRY_MS.length} tries`);
    }
    draining = false;
}

// ---------------------------------------------------------------- message text (#62, #63)
function isIgnoredJid(jid) {
    return !jid || /@g\.us$|@broadcast$|@newsletter$/.test(jid);
}
function textOf(message) {
    const c = normalizeMessageContent(message);
    if (!c) return null;
    const cap = (m) => (m?.caption ? ' ' + m.caption : '');
    if (c.conversation) return c.conversation;
    if (c.extendedTextMessage?.text) return c.extendedTextMessage.text;
    if (c.imageMessage) return '[Photo]' + cap(c.imageMessage);
    if (c.videoMessage) return (c.videoMessage.gifPlayback ? '[GIF]' : '[Video]') + cap(c.videoMessage);
    if (c.ptvMessage) return '[Video note]';   // a round video note: Baileys does not unwrap it into videoMessage
    if (c.audioMessage) return c.audioMessage.ptt ? '[Voice note]' : '[Audio]';
    if (c.stickerMessage) return '[Sticker]';
    if (c.documentMessage) return '[Document' + (c.documentMessage.fileName ? `: ${c.documentMessage.fileName}` : '') + ']' + cap(c.documentMessage);
    if (c.locationMessage || c.liveLocationMessage) return '[Location]';
    if (c.contactMessage) return '[Contact' + (c.contactMessage.displayName ? `: ${c.contactMessage.displayName}` : '') + ']';
    if (c.contactsArrayMessage) return '[Contacts]';
    if (c.reactionMessage) return c.reactionMessage.text ? `[Reaction ${c.reactionMessage.text}]` : null;   // removed reaction: nothing to show
    const poll = c.pollCreationMessage || c.pollCreationMessageV2 || c.pollCreationMessageV3 || c.pollCreationMessageV4 || c.pollCreationMessageV5;
    if (poll) return '[Poll' + (poll.name ? `: ${poll.name}` : '') + ']';   // every version WhatsApp has used
    if (c.eventMessage) return '[Event' + (c.eventMessage.name ? `: ${c.eventMessage.name}` : '') + ']';
    if (c.stickerPackMessage) return '[Sticker pack' + (c.stickerPackMessage.name ? `: ${c.stickerPackMessage.name}` : '') + ']';
    if (c.protocolMessage || c.senderKeyDistributionMessage) return null;   // housekeeping, not a message
    return null;
}

// ---------------------------------------------------------------- voice notes (in memory only; nothing is written to disk or logged)
function numberOf(v) {            // protobuf numbers may arrive as Long objects
    if (v == null) return 0;
    if (typeof v === 'object' && typeof v.toNumber === 'function') return v.toNumber();
    const n = Number(v);
    return Number.isFinite(n) ? n : 0;
}
// Returns { audio (base64), audioMime, audioSeconds } or null (too long/big, queue busy, or download failed).
// One download at a time, so a burst of voice notes never holds several audio buffers in memory together.
let voiceChain = Promise.resolve();
function fetchVoiceNote(m, audioMessage) {
    const run = voiceChain.then(() => fetchVoiceNoteNow(m, audioMessage));
    voiceChain = run.catch(() => {});
    return run;
}
async function fetchVoiceNoteNow(m, audioMessage) {
    if (!VOICE_ON) return null;
    const seconds = numberOf(audioMessage.seconds);
    if (seconds > VOICE_MAX_SECONDS || numberOf(audioMessage.fileLength) > VOICE_MAX_BYTES) return null;
    if (forwardQueue.length >= VOICE_QUEUE_MAX) return null;
    try {
        let buf = await withTimeout(
            downloadMediaMessage(m, 'buffer', {}, { logger: baileysLogger, reuploadRequest: sock.updateMediaMessage }),
            VOICE_DOWNLOAD_TIMEOUT_MS, 'voice note download');
        if (!buf || !buf.length || buf.length > VOICE_MAX_BYTES || forwardQueue.length >= VOICE_QUEUE_MAX) { buf = null; return null; }
        const audio = buf.toString('base64');
        buf = null;
        return { audio, audioMime: audioMessage.mimetype || 'audio/ogg; codecs=opus', audioSeconds: seconds };
    } catch (e) {
        log(`voice note download failed: ${e.message}`);
        return null;
    }
}

// ---------------------------------------------------------------- WhatsApp connection (#12, #61, #65)
let sock = null, ready = false, qrText = null, qrLogged = false;
let connecting = false, reconnectAttempt = 0, reconnectTimer = null, cachedVersion = null;
// Null-prototype maps: the keys come from callers (an invite code can be spelled "constructor"), so no inherited name may match.
const jidByChat = Object.create(null);    // <digits>@c.us -> real jid (filled by inbound traffic)
const inviteIds = Object.create(null);    // invite code -> group jid

function scheduleReconnect(why, immediate = false) {
    if (shuttingDown || reconnectTimer) return;
    const delay = immediate ? 1000 : Math.min(RECONNECT_MAX_MS, RECONNECT_MIN_MS * 2 ** reconnectAttempt);
    if (!immediate) reconnectAttempt++;
    log(`${why}; reconnect attempt ${reconnectAttempt} in ${Math.round(delay / 1000)} s`);
    reconnectTimer = setTimeout(() => { reconnectTimer = null; connect(); }, delay);
}

async function connect() {
    if (connecting || shuttingDown) return;
    connecting = true;
    try {
        restoreCredsIfCorrupt();
        const { state, saveCreds } = await useMultiFileAuthState(AUTH_DIR);
        if (!cachedVersion) {
            try { cachedVersion = (await fetchLatestBaileysVersion()).version; }
            catch (e) { log(`version fetch failed (${e.message}); using Baileys default`); }
        }
        sock = makeWASocket({
            ...(cachedVersion ? { version: cachedVersion } : {}),
            auth: state,
            logger: baileysLogger,
        });
        sock.ev.on('creds.update', saveCreds);
        sock.ev.on('connection.update', onConnectionUpdate);
        sock.ev.on('messages.upsert', onMessagesUpsert);
    } catch (e) {
        log(`connect() failed: ${e.stack || e}`);
        scheduleReconnect('connect error');
    } finally {
        connecting = false;
    }
}

function onConnectionUpdate(update) {
    const { connection, lastDisconnect, qr } = update;
    if (qr) {
        qrText = qr;
        if (!qrLogged) { log('QR ready; open /wa/pair to scan'); qrLogged = true; }
    }
    if (connection === 'open') {
        ready = true; qrText = null; qrLogged = false; reconnectAttempt = 0;
        log('connected to WhatsApp');
    } else if (connection === 'close') {
        ready = false;
        const status = lastDisconnect?.error?.output?.statusCode;
        if (status === DisconnectReason.loggedOut) {
            log('logged out by WhatsApp. Exiting. The link check at start sets whatsapp-baileys\\auth_state aside (not deleted) and opens /wa/pair to scan.');
            return shutdown('loggedOut', EXIT_LOGGED_OUT);
        }
        if (status === DisconnectReason.connectionReplaced) {
            log('connection replaced: another bridge instance is using this session. Exiting (not retrying).');
            return shutdown('connectionReplaced', EXIT_REPLACED);
        }
        // Baileys calls a stream error it does not know a bad session (500). WhatsApp's <ack> stream error is one:
        // the pairing is fine, so it is a dropped link and is reconnected.
        if (status === DisconnectReason.badSession && lastDisconnect?.error?.data?.tag !== 'ack') {
            log('bad session. Exiting (not retrying). If the link check at start sees it, whatsapp-baileys\\auth_state is set aside (not deleted) and /wa/pair opens to scan.');
            return shutdown('badSession', EXIT_BAD_SESSION);
        }
        // 515 = restartRequired: WhatsApp asks for an immediate reconnect right after pairing; not a failure.
        scheduleReconnect(`connection closed (status ${status})`, status === DisconnectReason.restartRequired);
    }
}

const isRepeat = makeSeen();

async function onMessagesUpsert({ messages, type }) {
    if (type !== 'notify') return;
    for (const m of messages) {
        if (!m.message || m.key.fromMe) continue;
        if (isRepeat(m.key.remoteJid, m.key.id)) { log(`repeat of message ${m.key.id} dropped`); continue; }  // the library can hand the same message up twice (CL-053)
        const senderJid = m.key.remoteJid;
        if (isIgnoredJid(senderJid)) continue;           // groups, Status, broadcast lists, channels: 1:1 only
        let text;
        try { text = textOf(m.message); } catch (e) { log(`message parse error: ${e.message}`); continue; }
        if (!text) continue;
        // Phone-number JIDs only: a @lid number is not a phone number, so it must never answer for "<digits>@c.us".
        if (senderJid.endsWith('@s.whatsapp.net')) jidByChat[senderJid.replace(/@.*$/, '@c.us')] = senderJid;
        const payload = { chatId: senderJid, body: clip(text, MAX_CHARS), pushName: m.pushName || '' };
        let audioMessage = null;
        try { audioMessage = normalizeMessageContent(m.message)?.audioMessage || null; } catch {}
        if (audioMessage) {
            const voice = await fetchVoiceNote(m, audioMessage);
            if (voice) Object.assign(payload, voice);
        }
        enqueueForward(payload);
    }
}

// ---------------------------------------------------------------- /send (#67, #106)
const sendCache = new Map();   // requestId -> promise of {id}; last SEND_CACHE_MAX kept

async function resolveJid(chatId, invite) {
    if (invite) {
        if (typeof invite !== 'string' || invite.length > 200) throw Object.assign(new Error('bad invite'), { status: 400 });
        const code = invite.replace(/^.*chat\.whatsapp\.com\//, '').replace(/[?#].*$/, '').replace(/[^A-Za-z0-9]/g, '');
        if (code.length < 10) throw Object.assign(new Error('bad invite'), { status: 400 });
        if (!inviteIds[code]) {
            const info = await withTimeout(sock.groupGetInviteInfo(code), SEND_TIMEOUT_MS, 'groupGetInviteInfo');
            inviteIds[code] = info && info.id;
        }
        if (!inviteIds[code]) throw Object.assign(new Error('invite not found'), { status: 404 });
        return inviteIds[code];
    }
    if (typeof chatId !== 'string' || !chatId || chatId.length > 64) throw Object.assign(new Error('bad chatId'), { status: 400 });
    if (/@lid$|@s\.whatsapp\.net$|@g\.us$/.test(chatId)) return chatId;
    let digits = null;
    if (/^\d+@c\.us$/.test(chatId)) {
        if (jidByChat[chatId]) return jidByChat[chatId];
        digits = chatId.replace(/@c\.us$/, '');
    } else if (/^\d+$/.test(chatId)) {
        digits = chatId;
    } else {
        throw Object.assign(new Error(`unsupported chat format: ${chatId}`), { status: 400 });
    }
    const found = await withTimeout(sock.onWhatsApp(digits), SEND_TIMEOUT_MS, 'onWhatsApp');
    if (!found || !found[0] || !found[0].exists) throw Object.assign(new Error('not on whatsapp'), { status: 404 });
    jidByChat[`${digits}@c.us`] = found[0].jid;
    return found[0].jid;
}

// `keep` is handed the send itself, before the time limit is applied to it: a send still going inside WhatsApp when
// the limit runs out can then be waited for by a retry under the same request id, instead of being sent again.
async function doSend(chatId, invite, text, keep) {
    let jid;
    try {
        jid = await resolveJid(chatId, invite);
    } catch (e) {
        // Nothing has gone yet, so a failed lookup is a sure "not sent" (503), never the 502 of a send
        // that may have reached WhatsApp: the morning brief may then try again.
        const status = e?.status || (/timed out/.test(String(e?.message)) ? 504 : 503);
        throw Object.assign(new Error(String(e?.message || e)), { status });
    }
    const sending = sock.sendMessage(jid, { text: clip(text, MAX_CHARS) }).then((sent) => ({ id: sent && sent.key && sent.key.id }));
    if (keep) keep(sending);
    return withTimeout(sending, SEND_TIMEOUT_MS, 'sendMessage');
}

function readBody(req) {
    return new Promise((resolve, reject) => {
        const chunks = []; let size = 0;
        req.on('data', (c) => {
            size += c.length;
            if (size > MAX_BODY_BYTES) { reject(Object.assign(new Error('body too large'), { status: 413 })); req.resume(); return; }
            chunks.push(c);
        });
        req.on('end', () => resolve(Buffer.concat(chunks).toString('utf8')));
        req.on('error', reject);
    });
}

// ---------------------------------------------------------------- HTTP (#66, #106, #116)
const server = http.createServer(async (req, res) => {
    try {
        if (!hostOk(req)) { res.writeHead(403); return res.end(); }
        const url = new URL(req.url, `http://${req.headers.host}`);
        // The query token is only for the browser opening /qr; every call from the server sends the header.
        const token = req.headers['x-assistant-token'] ?? (url.pathname === '/qr' ? url.searchParams.get('token') : null);
        if (!tokenOk(token)) { res.writeHead(403); return res.end(); }

        if (req.method === 'GET' && url.pathname === '/qr') {
            if (!qrText) {
                res.writeHead(200, { 'content-type': 'text/plain' });
                return res.end(ready ? 'Already connected.' : 'Waiting for QR...');
            }
            const img = await QRCode.toDataURL(qrText);
            res.writeHead(200, { 'content-type': 'text/html', 'cache-control': 'no-store' });
            return res.end(`<!doctype html><meta http-equiv="refresh" content="15"><body style="font-family:sans-serif;text-align:center"><img src="${img}"/><p>Refreshes every 15 s</p></body>`);
        }
        if (req.method === 'GET' && url.pathname === '/health') {
            return json(res, 200, { ready, queued: forwardQueue.length, reconnectAttempt, uptime: Math.round(process.uptime()), pid: process.pid });
        }
        if (req.method === 'POST' && url.pathname === '/shutdown') {
            json(res, 200, { ok: true });
            return shutdown('POST /shutdown');
        }
        if (req.method === 'POST' && url.pathname === '/send') {
            if (!ready || !sock) return json(res, 503, { error: 'not connected' });
            let body;
            try { body = JSON.parse(await readBody(req)); } catch (e) { return json(res, e.status || 400, { error: e.status === 413 ? 'body too large' : 'bad json' }); }
            const { chatId, invite, text, requestId } = body || {};
            if (typeof text !== 'string' || !text.trim()) return json(res, 400, { error: 'missing text' });
            if (requestId !== undefined && (typeof requestId !== 'string' || requestId.length > 64)) return json(res, 400, { error: 'bad requestId' });

            let duplicate = false, p;
            // A retry waits, within the same limit, for the first send under its id (still going or done).
            if (requestId && sendCache.has(requestId)) { p = withTimeout(sendCache.get(requestId), SEND_TIMEOUT_MS, 'sendMessage'); duplicate = true; }
            else {
                // Once the lookup is done the cache holds the send itself, which outlives a time-out; only a send
                // (or a lookup) that surely failed is forgotten, so it may be tried again under the same id.
                const forget = (q) => q.catch(() => { if (sendCache.get(requestId) === q) sendCache.delete(requestId); });
                p = doSend(chatId, invite, text, (sending) => {
                    if (requestId) { sendCache.set(requestId, sending); forget(sending); }
                });
                if (requestId) {
                    sendCache.set(requestId, p);
                    forget(p);
                    while (sendCache.size > SEND_CACHE_MAX) sendCache.delete(sendCache.keys().next().value);
                }
            }
            try {
                const { id } = await p;
                return json(res, 200, { status: 'sent', id, duplicate });
            } catch (e) {
                const status = e.status || (/timed out/.test(e.message) ? 504 : 502);
                log(`send error (${status}): ${e.message}`);
                return json(res, status, { error: e.message });
            }
        }
        res.writeHead(404); return res.end();
    } catch (e) {
        log(`http handler error: ${e.stack || e}`);
        if (!res.headersSent) res.writeHead(500);
        res.end();
    }
});
server.on('error', (e) => { log(`http server error: ${e.message}`); exit(1); });

server.listen(PORT, '127.0.0.1', () => {
    log(`bridge listening on 127.0.0.1:${PORT} (pid ${process.pid})`);
    connect();
});
setInterval(backupCreds, CREDS_BACKUP_MS).unref();
