# NOTES: tasks bridge

Purpose: how City's Tasks card is fed by her real tasks. Owner: the owner. Version 1.1.1, 2026-12-23 (1.1.1, 2026-12-23: where the Undo bar and the foot note stand; 1.1.0, 2026-11-26: the integration steps marked done and out-of-date lines brought true; 1.0.0: 2026-11-15).

## Hooked
- City's Tasks card (`tasksPanel`, `TASKS`, `taskUndo`) shows her open tasks. Her list comes from her socket message `tasks`, received through `CityBridge.chat.on('tasks')`. The bridge never opens a socket. Lines with the calendar mark are left out.
- Tick, pencil, x, Undo and Add go to her `POST /api/tasks/toggle`, `/edit`, `/delete`, `/restore`, `/add`. The card is redrawn from her answer, and from every list she sends. The Add box and an open edit box stay through that redraw, with their words, focus and caret; an edit box follows its task when the task moves, and closes with "That task is no longer in Tasks.md." when the task has left the list. If a change fails, her words show on the card's note line.
- Only the list scrolls. The Undo bar, the foot note and the Add box stand under it, in that order, so all three stay in sight. Undo is outside the list, so the bridge listens to its button by itself.
- The Add box sends an id of its own with each Add (header `Idempotency-Key`, 32 characters 0-9 and a-f). When an Add gets no yes, the same words sent again carry the same id, and her server writes them once. Other words, or the same words after a yes or after that task has left the list, get a new id. Her server remembers the last 200 ids until it restarts.
- City's typed "add a task" goes to `/api/tasks/add` too, with an id by the same rule.
- When she sends a changed list, Tasks blinks. Our own changes do not make it blink.

## What the integration did (done)
1. frontend\city\home\index.html loads `/city/bridge/bridge-tasks.js` with the other bridges, and frontend\city\home\boot.js attaches it **before** the chat bridge, so the list she sends when the socket opens is not missed.
2. This switch is in City's script, frontend\city\home\app-tool-panels.js, and the test checks for it (`PATCHES` in the test file):
   - before `function weekEvents() {` add the line `const tasksReal = () => !!(window.CityBridge && CityBridge.tasks && CityBridge.tasks.isLive());`
   - `<span class="sample">Sample</span>` (Tasks heading) -> `${tasksReal() ? '' : '<span class="sample">Sample</span>'}`
   - note: `${tasksReal() ? 'Your Tasks.md. A tick, an edit, a delete or an add is saved there.' : '<old sample words>'}`
   - `  tasksWire();` -> `  if (tasksReal()) CityBridge.tasks.wire(panel); else tasksWire();`
   - `function addTask(text) { TASKS.push(` -> `function addTask(text) { if (tasksReal()) return CityBridge.tasks.add(text); TASKS.push(`
   - the "add task" reply: drop "It's a sample list, so nothing is saved." when `tasksReal()`.
3. Run City's own check (`test=1`) without bridges. Its check T32 uses the sample list.

## Test
`tests\test_city_bridge_tasks.py`. The run uses headless Chrome and a stand-in for fetch, so her real Tasks.md is not touched. I looked at the live card and the Undo bar myself, and the look is City's. The bar's place after a delete is checked on the real page at his two screens' real page sizes by `tests\test_city_screen_fits.py`.

## Not hooked, and differences from her guides
- The week's events under the list come from City's `CAL_EV`, which the calendar bridge fills. Her old card used her calendar lines instead.
- Her old card's edit box stopped at 200 characters. The requirement and City allow 400, and the bridge follows 400.
