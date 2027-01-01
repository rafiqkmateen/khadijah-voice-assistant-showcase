# NOTES: WhatsApp bridge

Purpose: how The City's WhatsApp card runs on her real WhatsApp. Owner: the owner. Version 1.3.0 (1.3.0, 2026-12-25: what the two pencils say when a save does not go through, 82 passed; 1.2.1, 2026-11-26: the chat limit line brought true; 1.2.0, 2026-11-16: made true to today's code: the changes are in app.js, boot.js attaches chat last, 66 passed, a new message's event line, gold light and green glow are hooked; 1.1.0: exact City change, no eval; 1.0.0: first), 2026-12-25.

## Hooked
- **Incoming:** `wa_message` and `wa_sent` arrive through `CityBridge.chat.on`. Each message goes into City's own `waIncoming`, keyed by her real chat id.
- **Send:** the frame `{type:'wa_reply', chatId, text}` goes out through `CityBridge.chat.send`. The bridge never opens its own socket.
- **Name pencil:** `POST /wa/rename {chatId, label}`.
- **Language pencil:** `GET /wa/language?chatId=` to read it, `POST /wa/language {chatId, language}` to set it.
- **A pencil's save that does not go through:** the old name or language stays on the card and one line under it says why (`save()`). A list her server cannot use is answered 200 with `{ok: false, error}`, and `error` is shown as it is. A 400 says "That is not a language name." or that a name needs letters or numbers; any other refusal, a server fault and no answer each have their own line. Every line is under 95 letters: a longer one is cut off while a card is open.
- **A reply that does not go out:** the text comes back into the box. That covers a failed send, and a reply still in flight when the socket opens again (`hello`).
- **New message:** it always writes its event line and flashes the gold light. The green glow pulses five times too, except when that chat is already open on screen.

## What the integration changed (done, WhatsApp C31 block)
These changes are in City's script, frontend\city\home\app-tool-panels.js (the WhatsApp section; the request line is in app-click-and-talk.js), and change 12 is in frontend\city\home\city.css. They are kept here as the record of each "before" and "after"; three details have changed since: `waState()` also hands over the clock (`now: nowHHMM`), a time is drawn by `tmShow`, so it follows the clock you chose, and the sample note says "Inside the app these are your real WhatsApp chats". Change 3 was made in two places.
1. `function waIncoming(name, text) {` + `const id = name.toLowerCase()` → `function waIncoming(name, text, chatId) {` + `const id = chatId || name.toLowerCase()`.
2. In `waIncoming`:
   - `WA.push(c);` → `c.id = id; WA.push(c);`
   - `c.seq = ++waSeqN;` → `c.name = name; c.seq = ++waSeqN;`
3. `waOf(name.toLowerCase().replace(/\W+/g, ''))` → `waByName(name)`. This is in `waPanel` and in `route()`.
4. After the `const waPh = …` line, add these four lines. `waState` and `waClear` must be `function` declarations: the bridge calls them on `window`.
```
const waHost = () => (window.CityBridge && CityBridge.whatsapp && CityBridge.whatsapp.attached ? CityBridge.whatsapp : null);
const waKey = s => String(s || '').toLowerCase().replace(/\W+/g, '');
const waByName = n => { const k = waKey(n); return WA.find(c => c.id === k || waKey(c.name) === k) || WA.find(c => waKey(String(c.name).split(/\s+/)[0]) === k) || null; };
function waState() { return { list: WA, openId: waOpenId, nextSeq: () => ++waSeqN }; }
function waClear() { WA.length = 0; waOpenId = null; if (panel.classList.contains('open') && panel.dataset.tool === 'whatsapp') waRender(); else waSync(); }
```
5. `WhatsApp<span class="sample">Sample</span>` → `WhatsApp${waHost() ? '' : '<span class="sample">Sample</span>'}`
6. The note `Sample chats. Inside Khadijah … nothing is ever sent.` → `${waHost() ? 'Your real WhatsApp chats. A reply sent here goes out to the open chat.' : 'Sample chats. Inside Khadijah these are her real WhatsApp chats; here nothing is ever sent.'}`
7. The reply form:
   - `<form class="waReply">` → `<form class="waReply${c.failed ? ' failed' : ''}">`
   - `<button>Send</button></form>` → `<button${c.sending ? ' disabled' : ''}>Send</button></form>`
8. `waOpenId = r.dataset.chat; waRender(true);` → `waOpenId = r.dataset.chat; const h = waHost(); if (h) h.opened(waOpenId); waRender(true);`
9. `if (!b || !c) return;` (in `conv2`'s click handler) → add after it: `const h = waHost(); if (h && b.dataset.a === 'rename') return h.rename(c); if (h && b.dataset.a === 'lang') return h.language(c);`
10. `{ c.draft = inp.value;` → `{ c.draft = inp.value; c.failed = false; form.classList.remove('failed');`
11. `e.preventDefault(); reply('This is a sample.` → `e.preventDefault(); const h = waHost(); if (h) return h.send(c, inp.value); reply('This is a sample.`
12. CSS, after `.waReply .cnt.limit{color:#ff7a7a}`: `.waReply.failed input{border-color:#ff7a7a}.waReply button:disabled{opacity:.5}`
13. frontend\city\home\index.html loads `/city/bridge/bridge-whatsapp.js` with the other bridges, and frontend\city\home\boot.js attaches it before the chat bridge, which attaches last and opens the one socket.

## Test
`node tests\test_city_bridge_whatsapp.mjs` passes 82 of 82.
- City is played by a stand-in with changes 1 to 11 applied, and the real page is checked for changes 1 to 12.
- fetch, prompt and the chat bridge's socket are stubbed.
- eval is refused, as her page's security rules refuse it.

## Mismatches and limits
- **Chat limit:** City holds 10 (the owner's choice), which is within the 20 her server answers.
- **Sample chats:** they go when the bridge attaches, even with her server down. City then shows its own empty line.
- **No history endpoint:** a reload starts the list empty, as the guide says.
- **Over length:** these notes are over 250 words because the exact change list needs the room.
