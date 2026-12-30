# NOTES-chat

Purpose: how The City's chat bar is driven by her real chat path. Owner: the owner. Version 1.1.3, 2026-12-26 (1.1.3, 2026-12-26: a link whose address cannot be opened goes with `voice: false`, R-STP-55, 91 passed; 1.1.2, 2026-11-26: out-of-date lines brought true; 1.1.1, 2026-11-16: the check count is 60; 1.1.0, 2026-11-16: made true to today's code: the integration is done in app.js, boot.js attaches chat last, 58 passed, Whisper, live face, the Message Sam chip and Escape are hooked; 1.0.0: first version, 2026-11-15).

## What is hooked
- City `route(raw)` (bar, chips, mic) -> `CityBridge.chat.route(raw)` -> `{text, id}` on `/ws`, cancel first if a reply is in flight; stop/restart phrases -> `/api/kill` / `/api/restart`, as the old control-bar.js (removed) did.
- On connect: `nodes` from City's GRAPH and sections; a link whose address cannot be opened goes with `voice: false`.
- `response` / `error` -> City `reply()` and `setState()`; `audio` -> her real voice when City's speaker (`#voice.on`) is on.
- `hello` -> `#brand`, `#pill .pn`, `#title .k`, `#reply small`; model -> `#pillModel`.
- `open_node` -> City `cityOpenNode(id)` (renamed in the integrated page: her cards.js owns `openNode`); `open_section` -> `goHome` / `TOOLS[id]` / `openSection`.
- `announce(node)` (integration, 2026-11-15): her `shOpenNode` says the node's name, as the old ws-client.js (removed) did: cancel first, then `{type:'announce', id, nodeId}`.
- Server down: her "Not connected" line, quiet retry. The link says when the page was opened (`/ws?opened=<milliseconds>`), so an older tab that comes back never takes her from a newer one. Evicted by another tab, or refused for one: her "paused" line, no retry. file://: not attached.

## What the integration did (done, in City's own files)
1. City's script is frontend\city\home\app.js and the `app-*.js` files split from it (page 11.0 of the guide). Its `route(raw)`, in app-click-and-talk.js, hands each line to `CityBridge.chat.route(raw)` first and stops there when the bridge takes it.
2. Its `reply()` skips the browser's own voice while `CityBridge.chat.isLive()` says her real voice is on, and while `CityBridge.chat.paused()` says another tab has her.
3. CSS in frontend\city\home\city.css: `body.cb-chat #pill .sample{display:none}`.
4. frontend\city\home\index.html loads `/city/bridge/bridge-chat.js` with the other bridges, and frontend\city\home\boot.js attaches it LAST, so every other bridge's listeners are in place before the socket opens.
5. Chat owns the page's ONLY socket (her server evicts a second one). Other bridges use `CityBridge.chat.on(type, fn)` and `CityBridge.chat.send(obj)`; they must never open their own `/ws`.

## Test
`node tests\test_city_bridge_chat.mjs`: 108 passed, 0 failed.

## Hooked by the other bridges
- Spoken clips go to Whisper: frontend\city\bridge-mic.js loads her speech-input.js, which sends the clip to `POST /api/stt`.
- Her live mouth: frontend\city\bridge-mic.js loads her face-live.js and draws it in the face circle.
- The "Message Sam" chip (a sample name) is hidden while the bridges are on; City's other chips keep their labels.
- Escape stops her reply.

## Not hooked
- A new chip list goes on the change list.
