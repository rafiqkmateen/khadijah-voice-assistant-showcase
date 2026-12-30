// The City's WhatsApp card on her real WhatsApp path (the same path as frontend\whatsapp-card.js).
// In:  the socket's wa_message (a chat message, already translated to English by the server) and wa_sent (the answer to a reply).
// Out: a reply as the socket frame {type: 'wa_reply', chatId, text}; a contact's name as POST /wa/rename {chatId, label};
//      the reply language as GET /wa/language?chatId= and POST /wa/language {chatId, language}.
// City keeps drawing everything (its own waIncoming, waRender, unread rule and ten-chat cap); this file only feeds it and acts for it.
// It never opens a WebSocket: her server keeps one live page, so a second socket would throw the first one off. The chat bridge
// owns the page's only socket; this file joins it with CityBridge.chat.on(type, fn) and CityBridge.chat.send(obj). Her server
// sends `hello` first on every connect, so `hello` is the sign the socket (re)opened. receive() and useSocket() stay public for
// any other socket owner.
// The join (CL-182, 2026-11-15): a new message writes its event line, flashes the gold light and pulses the green glow five times
// unless that chat is open on screen; a reply that went out writes "WhatsApp: reply sent" (CityBridge.frame, shell-engine.js words).
// City asks this file through its waHost() hook (see frontend\city\NOTES-whatsapp.md for the small change in City's index.html).
(function () {
    'use strict';
    const WA_MSG_KEEP = 300; // hers: newest messages kept per chat on the page
    let page = null;
    let sendFrame = null; // the socket owner's send(obj) -> true when it went out, or null while no socket is open
    let unsubscribe = []; // CityBridge.chat.on() hands back one remover per message type

    // City's own state (its top-level WA, waOpenId and waSeqN), through City's waState() hook: no eval, which her page's
    // Content-Security-Policy (script-src 'self') would refuse.
    const state = () => page.waState();
    const chats = () => state().list;
    const chatOf = id => chats().find(c => c.id === id) || null;
    const openId = () => state().openId;
    const nextSeq = () => state().nextSeq();
    const panel = () => page.document.getElementById('panel');
    const shown = () => { const p = panel(); return !!p && p.classList.contains('open') && p.dataset.tool === 'whatsapp'; };
    const redraw = () => { if (shown()) page.waRender(false, true); else if (typeof page.waSync === 'function') page.waSync(); };
    const say = text => { if (typeof page.reply === 'function') page.reply(text); };
    // The screen's signals are Builder B's CityBridge.frame (the event line, the green glow, the gold light), called from here, where
    // a message lands, with her words (shell-engine.js); nothing is drawn when the frame is not on the page.
    const frame = (name, arg) => {
        try {
            const f = page && page.CityBridge && page.CityBridge.frame;
            if (f && typeof f[name] === 'function') f[name](arg);
        } catch (e) {
            /* the frame's business */
        }
    };
    const clock = () => { const d = new Date(); return String(d.getHours()).padStart(2, '0') + String(d.getMinutes()).padStart(2, '0'); };

    // Her api() in short: same origin, JSON in and out, a failed answer throws with its status.
    async function api(path, opts = {}) {
        const init = { method: opts.method || 'GET' };
        if (opts.json !== undefined) {
            init.headers = { 'Content-Type': 'application/json' };
            init.body = JSON.stringify(opts.json);
        }
        const ctrl = typeof page.AbortController === 'function' ? new page.AbortController() : null;
        const timer = ctrl ? page.setTimeout(() => ctrl.abort(), 20000) : null;
        if (ctrl) init.signal = ctrl.signal;
        try {
            const res = await page.fetch(path, init);
            if (!res.ok) {
                const err = new Error('HTTP ' + res.status);
                err.status = res.status;
                throw err;
            }
            return await res.json();
        } finally {
            if (timer) page.clearTimeout(timer);
        }
    }

    // The language replies to this chat go out in, as hers reads it after each message and each click on a row.
    async function loadLanguage(chatId) {
        try {
            const s = await api('/wa/language?chatId=' + encodeURIComponent(chatId));
            const c = page && chatOf(chatId);
            if (!c || !s || typeof s.language !== 'string') return;
            c.lang = s.language;
            c.manual = !!s.manual;
            if (chatId === openId()) redraw();
        } catch (e) {
            /* her server is away: the label stays as it was */
        }
    }

    // A pencil's save (`what`: name or language): her server's answer, or null when nothing new may be shown. The reason is then
    // said under the card: her own words when she refuses ({ok: false, error}), `badWord` for a 400, and "may not be saved" where
    // the page cannot know. Under 95 letters each: a longer line is cut off there while a card is open.
    async function save(path, json, what, badWord) {
        try {
            const d = await api(path, { method: 'POST', json });
            if (d && d.ok) return d;
            say((d && d.error) || `The ${what} was not saved.`);
        } catch (e) {
            if (e.status === 400) say(badWord);
            else if (e.status >= 500) say(`The server had a fault, so the ${what} may not be saved.`);
            else if (e.status) say(`The ${what} was not saved: the server refused it.`);
            else say(`No answer from the server, so the ${what} may not be saved.`);
        }
        return null;
    }

    // A reply that did not go out comes back into its box (never lost): the failed line in front of anything typed since.
    function giveBack(c, text) {
        const back = c.lastSent || text || '';
        c.draft = c.draft ? back + ' ' + c.draft : back;
        c.lastSent = '';
        c.failed = true;
    }

    function incoming(d) {
        const sender = String(d.from || 'Incoming Message');
        const chatId = String(d.chatId || d.from || 'default');
        // that chat is open on screen as it arrives (by its id, or by the sender's name, as City may key a chat either way)
        let seen = false;
        try {
            const o = shown() ? openId() : null;
            const oc = o ? chatOf(o) : null;
            seen = !!o && (o === chatId || (!!oc && (oc.id === chatId || (!!d.from && oc.name === d.from))));
        } catch (e) {
            seen = false;
        }
        try {
            page.waIncoming(sender, String(d.text || ''), chatId);
            const c = chatOf(chatId);
            if (c && c.msgs.length > WA_MSG_KEEP) c.msgs.splice(0, c.msgs.length - WA_MSG_KEEP);
        } finally {
            // a new message: its event line and the gold light; the green glow pulses five times unless that chat is open on screen
            frame('event', `WhatsApp: message from ${d.from || 'a contact'}`);
            frame('light', 'gold');
            if (!seen) frame('glow', 'whatsapp');
        }
        loadLanguage(chatId);
    }

    function answered(d) {
        if (d.ok) frame('event', 'WhatsApp: reply sent'); // shell-engine.js
        const c = chatOf(String(d.chatId || ''));
        if (!c) return;
        c.sending = false;
        if (d.ok) {
            c.msgs.push({ out: true, text: String(d.text || ''), time: clock() });
            if (c.msgs.length > WA_MSG_KEEP) c.msgs.shift();
            c.failed = false;
            c.lastSent = '';
            c.seq = nextSeq();
        } else {
            giveBack(c, d.text);
            say(`The reply to ${c.name} did not go out. Your text is back in the box.`);
        }
        redraw();
    }

    const bridge = {
        attached: false,

        attach(p) {
            if (bridge.attached) return;
            const proto = p && p.location && p.location.protocol;
            if (proto !== 'http:' && proto !== 'https:') return; // opened as a file: no server, City stays the prototype (as chat)
            page = p;
            bridge.attached = true;
            const chat = page.CityBridge && page.CityBridge.chat;
            if (chat && typeof chat.on === 'function' && typeof chat.send === 'function') {
                sendFrame = obj => chat.send(obj); // false while her socket is not open
                unsubscribe = [
                    chat.on('wa_message', d => bridge.receive(d)),
                    chat.on('wa_sent', d => bridge.receive(d)),
                    chat.on('hello', () => bridge.useSocket(obj => chat.send(obj)))
                ].filter(f => typeof f === 'function');
            }
            if (typeof page.waClear === 'function') page.waClear(); // City's sample chats go; her real ones arrive over the socket
        },

        detach() {
            for (const off of unsubscribe) off();
            unsubscribe = [];
            bridge.attached = false;
            sendFrame = null;
            page = null;
        },

        // Every message from the page's socket. True for the two that are WhatsApp's; the rest are left for the other bridges.
        receive(data) {
            if (!bridge.attached || !data || typeof data.type !== 'string') return false;
            if (data.type === 'wa_message') {
                incoming(data);
                return true;
            }
            if (data.type === 'wa_sent') {
                answered(data);
                return true;
            }
            return false;
        },

        // The socket (re)opened: no reply can still be in flight, so one that was is given back (hers: waReset). The chats stay.
        useSocket(send) {
            sendFrame = typeof send === 'function' ? send : null;
            if (!bridge.attached) return;
            let any = false;
            for (const c of chats()) {
                if (c.sending) {
                    c.sending = false;
                    giveBack(c, '');
                    any = true;
                }
            }
            if (any) redraw();
        },

        socketClosed() {
            sendFrame = null;
        },

        // ---- City's hand-offs (called through waHost() in City's WhatsApp card) ----

        // The reply box's Send: only to the open chat, only by its chat id; never through the chat bar or the voice.
        send(c, raw) {
            const text = String(raw || '').trim();
            if (!c || !text || c.sending) return;
            c.failed = false;
            if (!sendFrame || !sendFrame({ type: 'wa_reply', chatId: c.id, text })) {
                c.draft = String(raw);
                c.failed = true; // not connected: the text stays in the box
                redraw();
                say('Not connected to the server, so the reply was not sent. Your text is still in the box.');
                return;
            }
            c.draft = '';
            c.sending = true;
            c.lastSent = text; // the server echoes only 1000 characters back, so a failure restores from here
            c.seq = nextSeq();
            redraw();
        },

        // The name pencil: his own name for this chat, saved on her server (it is used before the sender's own name from then on).
        async rename(c) {
            const label = page.prompt('Save this contact as:', c.name || '');
            if (label === null || !String(label).trim()) return;
            const json = { chatId: c.id, label: String(label).trim() };
            const d = await save('/wa/rename', json, 'name', 'The name was not saved: it needs letters or numbers.');
            if (!d) return;
            c.name = d.label || json.label;
            redraw();
        },

        // The language pencil: the language replies to this contact go out in, or Auto to follow what they write.
        async language(c) {
            const answer = page.prompt(
                'Language your replies to this contact go out in, for example Spanish. Type English for no translation, or Auto to follow what they write:',
                c.manual ? c.lang : 'Auto'
            );
            if (answer === null) return;
            const s = await save('/wa/language', { chatId: c.id, language: String(answer).trim() }, 'language', 'That is not a language name.');
            if (!s) return;
            c.lang = s.language;
            c.manual = !!s.manual;
            redraw();
        },

        // A row was clicked: its language is read fresh, as hers does.
        opened(chatId) {
            if (chatId) loadLanguage(chatId);
        }
    };

    window.CityBridge = window.CityBridge || {};
    window.CityBridge.whatsapp = bridge;
})();
