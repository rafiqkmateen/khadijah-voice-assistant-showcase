# NOTES-home

Purpose: how The City's Home view is hooked to her own Home. Owner: the owner. Version 1.2.1, 2026-11-26 (1.2.1, 2026-11-26: out-of-date lines brought true; 1.2.0, 2026-11-25: Gemini Usage's tag wears its own mark from its own flag, 36 passed; 1.1.0, 2026-11-16: made true to today's code: the integration is done, 30 passed, the ready check backs off, her name, state word, date order and the event line are hooked; 1.0.0: first version, 2026-11-15).

## Hooked

- The Claude Usage and Gemini Usage Home tags (`#hpins .hpin[data-node="claude-usage"]` and `[data-node="gemini-usage"]`) each get class `is-limit` while their own limit is at 90% or more. The source and timing match her red halo (cards-claude-usage.js and cards-gemini-usage.js `refreshClaudeLimit` and `refreshGeminiLimit`): GET `/api/ready` every 2 seconds until `all` (while her server does not answer at all it backs off: 2, 4, 8, 16 and at most 30 seconds between asks; any answer brings back 2 seconds), then GET `/api/claude-limit-flag` and GET `/api/gemini-limit-flag` at once and every 5 minutes. Server down, not ready or `ok:false` for one of them: that tag's mark is left as it is, and it tries again quietly.
- A watcher on `#hpins` adds the mark when City's `buildHome()` makes the tags. It only adds the mark and never overwrites City.

## What the integration did (done)

1. frontend\city\home\index.html loads `/city/bridge/bridge-home.js` with the other bridges, and frontend\city\home\boot.js attaches it.
2. The one rule is in frontend\city\home\city.css. It copies the red of her old screen's `.home-node.is-limit`:
   `.hpin.is-limit .dot{box-shadow:0 0 0 2px rgba(255,90,110,.6),0 0 16px 3px rgba(255,90,110,.45)}`
3. Nothing to switch off. The Home tags carry no sample values, and City's clock already reads this PC's clock in HHMM.

## Test

`node tests\test_city_bridge_home.mjs`: 36 passed, 0 failed.

## Hooked by the other bridges

- Her name: the chat bridge writes it into City's title, `#brand` and the pill from her `hello`; her model goes to `#pillModel`.
- Her state word and mic: frontend\city\bridge-mic.js.
- Date order: the top strip's date follows her date order from her `hello` (frontend\city\bridge-cards.js). The time already matches hers.
- The event line: `#events`, lower left under the menu (frontend\city\bridge-frame.js).

## Not hooked, and why

- Network Doctor device alert: shown in the menu. It reads the saved device list (a GET), no scan.
