# Menu bridge notes

Purpose: City's menu opens her real cards. Owner: the owner. Version 1.4.1, 2026-11-26 (1.4.1, 2026-11-26: out-of-date lines brought true; 1.4.0, 2026-11-25: the AI entry's red mark says whose limit it is, 93 passed; 1.3.0, 2026-11-16: made true to today's code: menu-click narration, System's blink and Claude's red percentage are there now; 1.2.0: what the integration did; 1.1.0: her card code in City's own window).

## Hooked
- A node (a Home tag, a section tile, a voice "open") goes through City's `cityOpenNode`: City's own panel closes, then her `shOpenNode` opens her real card in her dock. A reserved lot (type tbu) keeps City's own card.
- A section shows City's own section page (the frame) and tells her `shGo`, so her shell knows where she is. Calendar, Tasks and WhatsApp are City's own bridged cards.
- The Home tags: her `cardOpened`, `unanchorCard`, `panelHold` and `panelRelease` are wrapped. Hers runs first, then City's `body.panelOpen` follows her card or debate panel, and City's `hushCaptions` fades the place title under it.
- Two window names are added: `shCloseCard` (City's `closePanel` and `cityOpenPanel` call it first) and `announceNode` (passes on to `CityBridge.chat.announce`).

## What the integration did (frontend\city\home)
- Her card code loads in City's window: core.js, shell-seams.js, card-system.js, companion-card.js, premiere-card.js, Leaflet, flight-planner.js, mission-planner-card.js, google-news-card.js, llm-assessment.js, the cards files (cards-*.js, page-settings.js, cards.js last), shell-core.js, shell-views.js. The old screen's core-status.js, ws-client.js, control-bar.js, tasks-agenda.js and whatsapp-card.js were removed; her-seams.js gives the few names her cards call from them.
- Renamed in City: `openNode`, `openPanel`, `hexRgb`, `gnMark`, `gnStory`, `gnTab` (city prefix). `calState`, `calGoto`, `WA_MAX_CHARS` and `waRender` stay: the files they clashed with were removed.
- Her dock is in the page; her-cards.css and the her-cards-*.css sheets (one per card job, loaded in order) hold her card rules, scoped to the dock.

## Against her guides
- Met: menu order and Escape closing the card.
- Met: a menu click starts narration (bridge-frame.js `narrateSection`); bridge-cards.js `marks()` draws the AI entry's red mark with whose limit it is ("Claude 93%" or "Gemini 95%", the higher of the two), System's blink, Network Doctor's red mark and the pulsing dot on a section that is fetching.
- Missing in City: node-row dots (City's menu has section buttons only, no node rows).

## Test
`node tests\test_city_bridge_menu.mjs`: 94 of 94 passed, including checks on the real page's code.
