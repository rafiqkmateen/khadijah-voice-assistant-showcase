# NOTES-her

Purpose: how the warnings around her (her globe's red moons) show around her small figure in The City. Owner: the owner. Version 1.2.0, 2026-11-26 (1.2.0, 2026-11-26: the integration steps marked done and out-of-date lines brought true; 1.1.0: the face circle can wear her planet, CL-196; 1.0.0: 2026-11-15). Version 1.3.0, 2026-12-23: the MIC reasons of her own ear, and her mic bridge tells them, change A7.

## What is hooked (frontend\city\bridge-her.js, `CityBridge.her`)
Her figure in City is `#pill` (face circle `.pf`; City's own floating `#planet` is hidden and never started). The face circle wears her face or her second look, the old screen's turning planet (`frontend\city\home\her-planet.js`, R-SCR-85); the red ring sits on `.pf` either way. Each live warning gives `.pf` a red ring (`#pill.cb-her-warn`) and a short red label in `#cbHerWarn`, which hangs over the pill's lower edge. The pill's title and aria-label list them too.
- NO AI ANSWERING (the problem `model`): the link is up (`CityBridge.chat.isLive()`) and no model is known 12 s after it came up, or `/api/health` failed 3 times in a row. The model comes from `hello`/`response` via `CityBridge.chat.on`, and from a change in `/api/health` `active_model`.
- MIC: the mic was refused (not-allowed), is missing, busy or unplugged (audio-capture) or is muted (muted), or her voice detector cannot be reached (voice-detector). It clears when she listens again; for a muted mic also when it is unmuted, turned off, or her chat link drops (it shows again when the link is back and the mic is still muted). Its label is larger, and `#cbHerFlash` flashes the screen red three times.
- `<DEVICE> NN%`: one per `/api/health` `low_batteries` entry (20 percent or lower).
- `/api/health` is polled only while the link is up: first at 3 s, then every 20 s, with an 8 s limit. A failed poll keeps the last batteries. A lost link has no warning around her.

## What the integration did (done)
1. frontend\city\home\index.html loads `/city/bridge/bridge-her.js` after City's script, and frontend\city\home\boot.js attaches it BEFORE the chat bridge, so hello is not missed.
2. Her mic bridge (bridge-mic.js) tells this one: `micError` with the reason, `micOk` when it is over.
3. `'#cbHerWarn'` is after `'#pill'` in `const FIXED = [...]` (app-fixed-parts.js).
4. These rules are in frontend\city\home\city.css:
```
#pill{--her-red:#ff2244}
#pill.cb-her-warn .pf{box-shadow:0 0 0 2.5px var(--her-red),0 0 16px 1px var(--her-red);animation:herwarn 2.4s ease-in-out infinite}
@keyframes herwarn{0%,100%{box-shadow:0 0 0 2.5px var(--her-red),0 0 10px 0 var(--her-red)}50%{box-shadow:0 0 0 2.5px var(--her-red),0 0 22px 4px var(--her-red)}}
#cbHerWarn{position:absolute;right:16px;top:calc(100% - 4px);display:flex;align-items:center;gap:5px;white-space:nowrap}
#cbHerWarn .w{font:600 10px/14px Consolas,'Segoe UI',monospace;letter-spacing:.08em;color:#ffd9de;background:rgba(40,6,12,.9);border:1px solid var(--her-red);border-radius:999px;padding:0 7px;box-shadow:0 0 10px -2px var(--her-red)}
#cbHerWarn .w.mic{font-size:12px;line-height:16px;padding:0 9px;color:#fff}
#cbHerFlash{position:fixed;inset:0;pointer-events:none;z-index:60;opacity:0;box-shadow:inset 0 0 160px 40px rgba(255,34,68,.75)}
#cbHerFlash.on{animation:herflash 1.5s ease-in-out}
@keyframes herflash{0%,33%,66%,100%{opacity:0}16%,50%,83%{opacity:1}}
@media (prefers-reduced-motion:reduce){#pill.cb-her-warn .pf{animation:none}#cbHerFlash.on{animation:none}}
```

## Test
`node tests\test_city_bridge_her.mjs`.

## Not hooked
- The Claude Usage and Gemini Usage warnings are on their Home tags (bridge-home.js), not around her.
