# NOTES: machine bridge

Purpose: how The City's machine readout is driven by her real machine data. Owner: the owner. Version 1.2.0, 2026-11-16 (1.2.0, 2026-11-16: made true to today's code: two dashes on a failed read, never the sample; amber and red levels and RAM in GB are hooked; 1.1.0, integration: City's sample switches itself off, no watcher; 1.0.0: first version).

## What is hooked

- City `#sysV` shows her `GET /api/hud/machine` (routes\hud.py). The bridge polls every 5 s with an 8 s timeout, as her old hud-telemetry.js (removed 2026-11-19) did.
- Same six names and units as City. TEMP is converted to Fahrenheit. With no graphics card, GPU, VIDEO MEM and TEMP read N/A.
- City's `drawSys` (frontend\city\home\app-today-and-system.js) asks `CityBridge.machine.isLive()` first, and draws no sample at all while the bridges are on (its `herOn`), not only while her numbers show. No watcher overwrites City's writes.
- Server unreachable or no readings: the bridge writes two dashes for every value, never City's sample numbers (frontend\city\bridge-machine.js `DASHES`). It keeps polling quietly, the numbers come back on a later poll, and it does not poll while the tab is hidden.
- Warning colours as her own MACHINE readout: a value turns amber, then red, after three high reads in a row (`HOLD = 3`).
- RAM and VIDEO MEM show used/total GB and percent.

## Test

`node tests\test_city_bridge_machine.mjs`: 29 passed, 0 failed. It runs City's real `drawSys`, cut from the integrated page.

## Not hookable

- It works only when served from her server, not from file.
